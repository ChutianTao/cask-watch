"""CLI entry point for cask-watch."""

import asyncio
import json
from pathlib import Path
from typing import Optional
import webbrowser

from rich.console import Console
from rich.table import Table
import typer

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import ComparisonResult, Provider, WhiskyCategory, WhiskyProduct
from cask_watch.output.export import to_markdown
from cask_watch.output.html import VALID_STYLES, ReportStyle, to_html
from cask_watch.output.table import build_comparison_table
from cask_watch.services.cache import PriceCache
from cask_watch.services.discovery import (
    DiscoveryCategory,
    DiscoveryMode,
    VALID_DISCOVERY_CATEGORIES,
    VALID_DISCOVERY_MODES,
    discover_lcbo_whiskies,
)
from cask_watch.services.orchestrator import run_comparison

app = typer.Typer(
    name="cask-watch",
    help="Multi-region whisky price comparison — LCBO vs China real street deals vs Overseas",
    invoke_without_command=True,
)


def _make_console(no_color: bool = False) -> Console:
    return Console(no_color=no_color)


def _load_products(file_path: Path | None = None, console: Console | None = None) -> list[WhiskyProduct]:
    """Load the curated SKU list from JSON."""
    out = console or Console()
    if file_path is None:
        file_path = Path(__file__).resolve().parent / "data" / "hot_skus.json"

    if not file_path.exists():
        out.print(f"[red]SKU list not found: {file_path}[/red]")
        raise typer.Exit(code=1)

    with open(file_path, encoding="utf-8") as f:
        raw = json.load(f)

    return [WhiskyProduct(**item) for item in raw]


@app.callback()
def _root_callback(ctx: typer.Context) -> None:
    """Run `compare` automatically when invoked with no subcommand."""
    if ctx.invoked_subcommand is None:
        compare(
            data_file=None,
            providers=None,
            output=Path("cask_watch_report.html"),
            style="amber",
            open_browser=False,
            no_cache=False,
            no_color=False,
        )


@app.command()
def compare(
    data_file: Optional[Path] = typer.Option(
        None,
        "--data",
        "-d",
        help="Path to the SKU list JSON file (default: built-in hot_skus.json).",
    ),
    providers: Optional[str] = typer.Option(
        None,
        "--providers",
        "-p",
        help=f"Comma-separated providers to query (default: all). Options: {', '.join(p.value for p in Provider)}",
    ),
    output: Optional[Path] = typer.Option(
        Path("cask_watch_report.html"),
        "--output",
        "-o",
        help="Report file path (.html, .md, or .json). Pass '' to skip file output.",
    ),
    style: str = typer.Option(
        "amber",
        "--style",
        "-s",
        help="HTML report style: 'amber' (dark lounge), 'editorial' (buyer matrix), 'bento' (bottle cards), or 'all'.",
    ),
    open_browser: bool = typer.Option(
        False,
        "--open",
        "-b",
        help="Automatically open the generated HTML report in your default browser.",
    ),
    no_cache: bool = typer.Option(
        False,
        "--no-cache",
        help="Bypass the SQLite price cache and force fresh queries.",
    ),
    no_color: bool = typer.Option(
        False,
        "--no-color",
        help="Disable colored terminal output.",
    ),
) -> None:
    """Compare whisky prices across LCBO & Chinese real deal channels and generate a report."""
    console = _make_console(no_color=no_color)
    settings = Settings()

    try:
        products = _load_products(data_file, console=console)
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[red]Failed to load SKU data: {e}[/red]")
        raise typer.Exit(code=1)

    provider_filter: list[Provider] | None = None
    if providers:
        try:
            provider_filter = [Provider(p.strip()) for p in providers.split(",") if p.strip()]
        except ValueError as e:
            opts = [p.value for p in Provider]
            console.print(f"[red]Invalid provider: {e}. Valid options: {opts}[/red]")
            raise typer.Exit(code=1)

    style_key = style.strip().lower()
    if style_key != "all" and style_key not in VALID_STYLES:
        console.print(f"[red]Invalid style '{style}'. Choose from: {', '.join(VALID_STYLES)}, or 'all'.[/red]")
        raise typer.Exit(code=1)

    with console.status(f"[bold]Querying {len(products)} whiskies concurrently (LCBO + 国内实际成交行情)...[/bold]"):
        result = asyncio.run(
            run_comparison(
                products=products,
                providers=provider_filter,
                settings=settings,
                use_cache=not no_cache,
            )
        )

    console.print(build_comparison_table(result))
    _print_summary(console, result)

    if output and str(output).strip() not in ("", "."):
        written_paths = _write_outputs(result, output, style_key)
        for path in written_paths:
            console.print(f"[green]✔ Report saved to:[/green] [bold]{path.resolve()}[/bold]")
        if open_browser:
            html_targets = [p for p in written_paths if p.suffix.lower() == ".html"]
            for target in html_targets[:1]:
                webbrowser.open(target.resolve().as_uri())


def _write_outputs(result: ComparisonResult, output: Path, style_key: str) -> list[Path]:
    suffix = output.suffix.lower()
    if suffix == ".json":
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return [output]

    if suffix == ".md":
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(to_markdown(result), encoding="utf-8")
        return [output]

    # Default to HTML report(s)
    base_out = output if suffix == ".html" else output.with_suffix(".html")
    base_out.parent.mkdir(parents=True, exist_ok=True)

    if style_key == "all":
        written: list[Path] = []
        stem = base_out.stem
        for s in VALID_STYLES:
            p = base_out.with_name(f"{stem}_{s}.html")
            p.write_text(to_html(result, style=s), encoding="utf-8")
            written.append(p)
        return written

    chosen_style: ReportStyle = style_key  # type: ignore[assignment]
    base_out.write_text(to_html(result, style=chosen_style), encoding="utf-8")
    return [base_out]


def _print_summary(console: Console, result: ComparisonResult) -> None:
    total = len(result.rows)
    lcbo_cnt = sum(1 for r in result.rows if Provider.LCBO in r.prices)
    cn_cnt = sum(1 for r in result.rows if Provider.CN_MARKET in r.prices)
    cn_live = sum(
        1
        for r in result.rows
        if Provider.CN_MARKET in r.prices and (r.prices[Provider.CN_MARKET].sample_count or 0) > 0
    )
    err_cnt = sum(len(r.errors) for r in result.rows)

    console.print(
        f"\n[dim]LCBO 实时价: {lcbo_cnt}/{total}  ·  "
        f"国内成交价: {cn_cnt}/{total} ({cn_live} 款实时爆料中位 + {cn_cnt - cn_live} 款参考行情)  ·  "
        f"汇率: 1 CNY = ${result.rate_cny_to_cad:.4f} CAD[/dim]"
    )
    if err_cnt:
        console.print(f"[yellow]⚠ {err_cnt} provider request(s) encountered warnings/errors.[/yellow]")


@app.command()
def discover(
    mode: str = typer.Option(
        "hybrid",
        "--mode",
        "-m",
        help="Discovery mode: 'hybrid' (on-sale + top sellers), 'on-sale' (LCBO promos only), or 'top' (monthly best sellers).",
    ),
    category: str = typer.Option(
        "fine",
        "--category",
        "-c",
        help="Whisky category: 'fine' (Scotch/Japanese/Irish/Bourbon), 'scotch', 'single-malt', 'japanese', 'bourbon', 'irish', or 'all'.",
    ),
    limit: int = typer.Option(
        20,
        "--limit",
        "-n",
        min=1,
        max=60,
        help="Maximum number of live LCBO SKUs to discover and compare.",
    ),
    min_price: float = typer.Option(
        40.0,
        "--min-price",
        help="Minimum LCBO price in CAD.",
    ),
    max_price: float = typer.Option(
        250.0,
        "--max-price",
        help="Maximum LCBO price in CAD.",
    ),
    max_ratio: Optional[float] = typer.Option(
        None,
        "--max-ratio",
        help="Optional filter: hide bottles where LCBO price exceeds this multiple of CN price (e.g. 1.8).",
    ),
    sort: str = typer.Option(
        "value",
        "--sort",
        help="Sort output rows by: 'value' (best LCBO vs CN ratio first), 'discount' (biggest LCBO promo first), or 'rank' (LCBO sales rank).",
    ),
    data_file: Optional[Path] = typer.Option(
        None,
        "--data",
        "-d",
        help="Curated SKU JSON for reusing refined Chinese matching rules (default: built-in hot_skus.json).",
    ),
    output: Optional[Path] = typer.Option(
        Path("cask_watch_discover.html"),
        "--output",
        "-o",
        help="Report file path (.html, .md, or .json). Pass '' to skip file output.",
    ),
    style: str = typer.Option(
        "amber",
        "--style",
        "-s",
        help="HTML report style: 'amber', 'editorial', 'bento', or 'all'.",
    ),
    open_browser: bool = typer.Option(
        False,
        "--open",
        "-b",
        help="Automatically open the generated HTML report in your default browser.",
    ),
    no_cache: bool = typer.Option(
        False,
        "--no-cache",
        help="Bypass the SQLite price cache and force fresh queries.",
    ),
    no_color: bool = typer.Option(
        False,
        "--no-color",
        help="Disable colored terminal output.",
    ),
) -> None:
    """Discover live LCBO on-sale & best-selling whiskies and compare against China deal prices."""
    console = _make_console(no_color=no_color)
    settings = Settings()

    mode_key = mode.strip().lower()
    if mode_key not in VALID_DISCOVERY_MODES:
        console.print(f"[red]Invalid mode '{mode}'. Choose from: {', '.join(VALID_DISCOVERY_MODES)}[/red]")
        raise typer.Exit(code=1)

    cat_key = category.strip().lower()
    if cat_key not in VALID_DISCOVERY_CATEGORIES:
        console.print(
            f"[red]Invalid category '{category}'. Choose from: {', '.join(VALID_DISCOVERY_CATEGORIES)}[/red]"
        )
        raise typer.Exit(code=1)

    sort_key = sort.strip().lower()
    if sort_key not in ("value", "discount", "rank"):
        console.print("[red]Invalid sort. Choose from: value, discount, rank[/red]")
        raise typer.Exit(code=1)

    style_key = style.strip().lower()
    if style_key != "all" and style_key not in VALID_STYLES:
        console.print(f"[red]Invalid style '{style}'. Choose from: {', '.join(VALID_STYLES)}, or 'all'.[/red]")
        raise typer.Exit(code=1)

    curated: list[WhiskyProduct] = []
    try:
        curated = _load_products(data_file, console=console)
    except (typer.Exit, Exception):
        curated = []

    with console.status(
        f"[bold]Discovering live LCBO whiskies (mode={mode_key}, category={cat_key}, limit={limit})...[/bold]"
    ):
        chosen_mode: DiscoveryMode = mode_key  # type: ignore[assignment]
        chosen_cat: DiscoveryCategory = cat_key  # type: ignore[assignment]
        products, preloaded_lcbo = asyncio.run(
            discover_lcbo_whiskies(
                mode=chosen_mode,
                category=chosen_cat,
                limit=limit,
                min_price_cad=min_price,
                max_price_cad=max_price,
                curated_products=curated,
                settings=settings,
            )
        )

    if not products:
        console.print("[yellow]No matching LCBO whiskies found for the given filters.[/yellow]")
        raise typer.Exit(code=0)

    on_sale_cnt = sum(1 for p in products if p.lcbo_on_sale)
    curated_hits = sum(1 for p in products if p.discovery_source and "+curated" in p.discovery_source)
    console.print(
        f"[cyan]Discovered {len(products)} live LCBO whiskies[/cyan] "
        f"[dim](促销 {on_sale_cnt} 款 · 命中本地精校词库 {curated_hits} 款)[/dim]"
    )

    with console.status(f"[bold]Comparing {len(products)} discovered whiskies against CN deals...[/bold]"):
        result = asyncio.run(
            run_comparison(
                products=products,
                settings=settings,
                use_cache=not no_cache,
                preloaded_lcbo_prices=preloaded_lcbo,
            )
        )

    # Optional ratio filter (drop bottles where LCBO is way more expensive than CN)
    if max_ratio is not None and max_ratio > 0:
        kept = []
        for row in result.rows:
            lcbo = row.prices.get(Provider.LCBO)
            cn = row.prices.get(Provider.CN_MARKET)
            if lcbo and cn and lcbo.price_cad_per_750ml and cn.price_cad_per_750ml and cn.price_cad_per_750ml > 0:
                if float(lcbo.price_cad_per_750ml / cn.price_cad_per_750ml) > max_ratio:
                    continue
            kept.append(row)
        dropped = len(result.rows) - len(kept)
        result.rows = kept
        if dropped:
            console.print(f"[dim]Filtered out {dropped} bottle(s) exceeding {max_ratio:.2f}x CN price.[/dim]")

    # Sort rows according to user preference
    if sort_key == "value":
        def _value_key(r):
            # Lower cn_vs_lcbo_savings_pct means LCBO is better value (negative = LCBO cheaper)
            pct = r.cn_vs_lcbo_savings_pct
            return (0, pct) if pct is not None else (1, 0.0 if r.product.lcbo_on_sale else 1.0)
        result.rows.sort(key=_value_key)
    elif sort_key == "discount":
        def _discount_key(r):
            lp = r.prices.get(Provider.LCBO)
            if lp and lp.is_on_sale and lp.regular_price_local and lp.regular_price_local > lp.price_local:
                return (0, -float(lp.regular_price_local - lp.price_local))
            return (1, r.product.lcbo_sell_rank_monthly or 999999)
        result.rows.sort(key=_discount_key)
    elif sort_key == "rank":
        result.rows.sort(key=lambda r: r.product.lcbo_sell_rank_monthly or 999999)

    console.print(build_comparison_table(result))
    _print_summary(console, result)

    if output and str(output).strip() not in ("", "."):
        written_paths = _write_outputs(result, output, style_key)
        for path in written_paths:
            console.print(f"[green]✔ Report saved to:[/green] [bold]{path.resolve()}[/bold]")
        if open_browser:
            html_targets = [p for p in written_paths if p.suffix.lower() == ".html"]
            for target in html_targets[:1]:
                webbrowser.open(target.resolve().as_uri())


@app.command("list")
def list_skus(
    data_file: Optional[Path] = typer.Option(None, "--data", "-d", help="Custom SKU JSON file."),
) -> None:
    """List all tracked SKUs."""
    console = _make_console()
    products = _load_products(data_file, console=console)

    table = Table(title=f"Tracked Whisky SKUs ({len(products)})")
    table.add_column("SKU", style="dim")
    table.add_column("Brand")
    table.add_column("中文名")
    table.add_column("English Name")
    table.add_column("Age", justify="right")
    table.add_column("Vol", justify="right")
    table.add_column("Category")

    for p in products:
        table.add_row(
            p.sku,
            p.brand,
            p.name_cn or "-",
            p.name,
            f"{p.age_years}yr" if p.age_years else "NAS",
            f"{p.volume_ml}ml",
            p.category.value if isinstance(p.category, WhiskyCategory) else str(p.category),
        )

    console.print(table)


@app.command()
def show(
    sku: str = typer.Argument(..., help="LCBO SKU to look up"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Bypass cache."),
) -> None:
    """Show cross-region comparison details for a single SKU."""
    console = _make_console()
    products = _load_products(console=console)

    match = next((p for p in products if p.sku == sku), None)
    if match is None:
        console.print(f"[red]SKU {sku} not found in tracked list[/red]")
        raise typer.Exit(code=1)

    result = asyncio.run(run_comparison(products=[match], use_cache=not no_cache))
    console.print(build_comparison_table(result))


@app.command("cache-stats")
def cache_stats() -> None:
    """Show price cache statistics."""
    console = _make_console()
    with PriceCache() as cache:
        stats = cache.stats()
        console.print("[bold]Price Cache[/bold]")
        console.print(f"  Total entries: {stats['total']}")
        console.print(f"  Fresh (<1h):   {stats['fresh']}")
        console.print(f"  Expired:       {stats['expired']}")
        console.print(f"  Location:      {cache.db_path}")


@app.command("cache-clear")
def cache_clear() -> None:
    """Clear all cached prices and FX metadata."""
    console = _make_console()
    with PriceCache() as cache:
        cache.clear()
    console.print("[green]Cache cleared[/green]")
