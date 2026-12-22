"""Rich terminal table rendering for comparison results."""

from rich import box
from rich.style import Style
from rich.table import Table

from cask_watch.models.whiskey import ComparisonResult, ComparisonRow, PricePoint, Provider
from cask_watch.output.formatting import format_money, format_product_label

ROW_EVEN = Style(bgcolor="default")
ROW_ODD = Style(bgcolor="grey15")

# Ordered display specification: (Provider, short header)
COLUMN_SPECS: list[tuple[Provider, str]] = [
    (Provider.LCBO, "LCBO"),
    (Provider.CN_MARKET, "国内成交"),
    (Provider.JD, "JD"),
    (Provider.TAOBAO, "TB"),
    (Provider.WHISKY_EXCHANGE, "TWE"),
    (Provider.MASTER_OF_MALT, "MoM"),
]


def _any_provider_data(result: ComparisonResult, provider: Provider) -> bool:
    return any(
        provider in row.prices or provider in row.search_urls
        for row in result.rows
    )


def build_comparison_table(result: ComparisonResult) -> Table:
    """Build a Rich Table showing normalized CAD/750ml & domestic CNY transaction prices."""
    active = [
        (prov, label)
        for prov, label in COLUMN_SPECS
        if _any_provider_data(result, prov)
    ]
    if not active:
        active = [COLUMN_SPECS[0]]

    price_col_count = sum(
        1 for prov, _ in active
        if any(prov in r.prices for r in result.rows)
    )
    show_cheapest = price_col_count >= 2
    show_delta = (
        any(Provider.LCBO in r.prices for r in result.rows)
        and any(Provider.CN_MARKET in r.prices for r in result.rows)
    )

    table = Table(
        title=(
            f"Whisky Price Comparison  —  CAD / 750ml  "
            f"(1 CNY = ${result.rate_cny_to_cad:.3f} CAD)"
        ),
        box=box.ROUNDED,
        title_style="bold white",
        header_style="bold cyan",
        border_style="grey50",
        pad_edge=False,
        collapse_padding=True,
    )

    table.add_column("Product", style="bold white", overflow="fold", min_width=20, max_width=34)

    for prov, label in active:
        width = 16 if prov == Provider.CN_MARKET else (10 if prov == Provider.LCBO else 5)
        table.add_column(label, justify="right", min_width=width, header_style="bold cyan")

    if show_delta:
        table.add_column("差价", justify="right", min_width=10, header_style="bold yellow")

    for i, row in enumerate(result.rows):
        row_style = ROW_ODD if i % 2 else ROW_EVEN
        label = format_product_label(row.product)
        if row.product.name_cn:
            label = f"{row.product.name_cn}\n[dim]{label}[/dim]"
        lcbo_pt = row.prices.get(Provider.LCBO)
        sell_rank = (
            lcbo_pt.sell_rank_monthly
            if (lcbo_pt is not None and lcbo_pt.sell_rank_monthly is not None)
            else row.product.lcbo_sell_rank_monthly
        )
        if sell_rank:
            label += f" [dim](#{sell_rank})[/dim]"

        cheapest = row.cheapest if show_cheapest else None
        cells = [
            _render_cell(row, prov, cheapest)
            for prov, _ in active
        ]
        if show_delta:
            cells.append(_render_delta(row))

        table.add_row(label, *cells, style=row_style)

    has_links = any(
        prov not in r.prices and prov in r.search_urls
        for r in result.rows
        for prov, _ in active
    )
    parts = []
    if show_cheapest:
        parts.append("▼ = 折算750ml更低价")
    if has_links:
        parts.append("🔗 = 搜索直达")
    if parts:
        table.caption = "[dim]" + "  ·  ".join(parts) + "[/dim]"

    return table


def _render_cell(
    row: ComparisonRow,
    provider: Provider,
    cheapest: PricePoint | None,
) -> str:
    price = row.prices.get(provider)
    if price is not None:
        cad_val = price.price_cad_per_750ml
        if provider == Provider.CN_MARKET and cad_val is not None:
            text = f"{format_money(price.price_local, price.currency)} (${cad_val:,.0f})"
        elif cad_val is not None:
            text = f"${cad_val:,.2f}"
            if (
                provider == Provider.LCBO
                and price.is_on_sale
                and price.regular_price_local is not None
                and price.regular_price_local > price.price_local
            ):
                save = price.regular_price_local - price.price_local
                text += f"\n[green]促销-${save:.0f}[/green]"
        else:
            text = format_money(price.price_local, price.currency)

        if not price.in_stock:
            text = f"{text} [dim](缺)[/dim]"
        if cheapest is not None and price is cheapest:
            return f"[bold green]▼{text}[/bold green]"
        return text

    url = row.search_urls.get(provider)
    if url:
        return f"[link={url}]🔗[/link]"
    return "·"


def _render_delta(row: ComparisonRow) -> str:
    pct = row.cn_vs_lcbo_savings_pct
    if pct is None:
        return "[dim]—[/dim]"
    if pct >= 3:
        return f"[bold green]国内-{pct:.0f}%[/bold green]"
    if pct <= -3:
        return f"[bold cyan]LCBO-{-pct:.0f}%[/bold cyan]"
    return "[dim]持平[/dim]"
