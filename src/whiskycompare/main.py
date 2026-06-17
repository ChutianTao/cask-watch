"""CLI entry point for whiskycompare."""

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import WhiskyProduct, WhiskyCategory, Provider, ComparisonResult
from whiskycompare.output.table import build_comparison_table
from whiskycompare.providers.lcbo import LcboProvider
from whiskycompare.providers.whisky_exchange import WhiskyExchangeProvider
from whiskycompare.providers.master_of_malt import MasterOfMaltProvider
from whiskycompare.providers.jd import JdProvider
from whiskycompare.providers.taobao import TaobaoProvider
from whiskycompare.providers.registry import ProviderRegistry
from whiskycompare.services.orchestrator import run_comparison

app = typer.Typer(
    name="whiskycompare",
    help="Multi-region whisky price comparison — LCBO vs China vs Overseas",
)
console = Console()


def _load_products(file_path: Path | None = None) -> list[WhiskyProduct]:
    """Load the curated SKU list from JSON."""
    if file_path is None:
        file_path = Path(__file__).resolve().parent / "data" / "hot_skus.json"

    if not file_path.exists():
        console.print(f"[red]SKU list not found: {file_path}[/red]")
        raise typer.Exit(code=1)

    with open(file_path) as f:
        raw = json.load(f)

    return [WhiskyProduct(**item) for item in raw]


def _register_providers() -> None:
    """Register all available providers."""
    ProviderRegistry.register(LcboProvider())
    ProviderRegistry.register(WhiskyExchangeProvider())
    ProviderRegistry.register(MasterOfMaltProvider())
    ProviderRegistry.register(JdProvider())
    ProviderRegistry.register(TaobaoProvider())


@app.command()
def compare(
    data_file: Optional[Path] = typer.Option(
        None,
        "--data",
        "-d",
        help="Path to the SKU list JSON file (default: data/hot_skus.json)",
    ),
    providers: Optional[str] = typer.Option(
        None,
        "--providers",
        "-p",
        help="Comma-separated providers to query (default: all). Options: lcbo, jd, taobao, whisky_exchange, master_of_malt",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Export results to a file. Format auto-detected from extension (.json, .md, .txt).",
    ),
    no_cache: bool = typer.Option(
        False,
        "--no-cache",
        help="Bypass the price cache and force fresh queries.",
    ),
    no_color: bool = typer.Option(
        False,
        "--no-color",
        help="Disable colored output.",
    ),
) -> None:
    """Compare whisky prices across all providers for all tracked SKUs."""
    _register_providers()

    try:
        products = _load_products(data_file)
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[red]Failed to load SKU data: {e}[/red]")
        raise typer.Exit(code=1)

    # Parse provider filter
    provider_filter = None
    if providers:
        try:
            provider_filter = [Provider(p.strip()) for p in providers.split(",")]
        except ValueError as e:
            console.print(f"[red]Invalid provider: {e}. Options: {[p.value for p in Provider]}[/red]")
            raise typer.Exit(code=1)

    with console.status(f"[bold]Querying {len(products)} products across providers...[/bold]"):
        import asyncio
        result = asyncio.run(
                run_comparison(products=products, providers=provider_filter, use_cache=not no_cache)
            )

    table = build_comparison_table(result)
    console.print(table)

    # Summary
    prices_found = sum(
        1 for row in result.rows
        if row.lcbo_price or row.jd_best or row.taobao_best or row.whisky_exchange or row.master_of_malt
    )
    console.print(f"\n[dim]{prices_found}/{len(result.rows)} products have pricing data[/dim]")

    if output:
        suffix = output.suffix.lower()
        if suffix == ".md":
            from whiskycompare.output.export import to_markdown
            output.write_text(to_markdown(result), encoding="utf-8")
        elif suffix == ".txt":
            from io import StringIO
            buf = StringIO()
            c2 = Console(file=buf, width=80, force_terminal=False)
            c2.print(table)
            c2.print(f"\n{prices_found}/{len(result.rows)} products have pricing data")
            output.write_text(buf.getvalue(), encoding="utf-8")
        else:
            output.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        console.print(f"[green]Results saved to {output}[/green]")


@app.command()
def list() -> None:
    """List all tracked SKUs."""
    _register_providers()

    try:
        products = _load_products()
    except typer.Exit:
        raise

    table = Table(title=f"Tracked Whisky SKUs ({len(products)})")
    table.add_column("SKU", style="dim")
    table.add_column("Brand")
    table.add_column("Name")
    table.add_column("Age")
    table.add_column("Vol (ml)")
    table.add_column("Category")

    for p in products:
        table.add_row(
            p.sku,
            p.brand,
            p.name,
            str(p.age_years) if p.age_years else "-",
            str(p.volume_ml),
            p.category.value if isinstance(p.category, WhiskyCategory) else p.category,
        )

    console.print(table)


@app.command()
def show(
    sku: str = typer.Argument(..., help="LCBO SKU to look up"),
) -> None:
    """Show details for a single SKU."""
    _register_providers()

    try:
        products = _load_products()
    except typer.Exit:
        raise

    match = next((p for p in products if p.sku == sku), None)
    if match is None:
        console.print(f"[red]SKU {sku} not found in tracked list[/red]")
        raise typer.Exit(code=1)

    import asyncio
    result = asyncio.run(run_comparison(products=[match]))

    table = build_comparison_table(result)
    console.print(table)


@app.command()
def cache_stats() -> None:
    """Show price cache statistics."""
    from whiskycompare.services.cache import PriceCache
    cache = PriceCache()
    stats = cache.stats()
    console.print(f"[bold]Price Cache[/bold]")
    console.print(f"  Total entries: {stats['total']}")
    console.print(f"  Fresh (<1h):   {stats['fresh']}")
    console.print(f"  Expired:       {stats['expired']}")
    console.print(f"  Location:      {cache._db_path}")


@app.command()
def cache_clear() -> None:
    """Clear all cached prices."""
    from whiskycompare.services.cache import PriceCache
    cache = PriceCache()
    cache.clear()
    console.print("[green]Cache cleared[/green]")
