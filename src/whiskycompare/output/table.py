"""Rich table rendering for comparison results."""

from whiskycompare.models.whiskey import ComparisonResult, PricePoint

from rich import box
from rich.table import Table
from rich.style import Style

# Zebra striping for readability
ROW_EVEN = Style(bgcolor="default")
ROW_ODD = Style(bgcolor="grey15")


_STRIP_SUFFIXES = [
    " Single Malt Scotch Whisky",
    " Single Malt Scotch Whiskey",
    " Single Malt Whisky",
    " Single Malt Whiskey",
    " Blended Scotch Whisky",
    " Blended Malt Scotch Whisky",
    " Blended Japanese Whisky",
    " Blended Malt",
    " Scotch Whisky",
    " Irish Whiskey",
    " Canadian Whisky",
    " Japanese Whisky",
]


def _clean_name(name: str) -> str:
    """Strip redundant category suffixes from product names."""
    for suffix in _STRIP_SUFFIXES:
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name


def _fmt_price(price: PricePoint | None) -> str:
    """Format a price for table display."""
    if price is None:
        return "-"
    c = price.currency.value
    if c == "CNY":
        return f"¥{price.price_local:,.0f}"
    elif c == "GBP":
        return f"£{price.price_local:,.2f}"
    elif c == "EUR":
        return f"€{price.price_local:,.2f}"
    else:
        return f"${price.price_local:,.2f}"


def _cell_or_link(price: PricePoint | None, url: str | None, cheapest: PricePoint | None) -> str:
    """Build a table cell: price if available, search link if not, '-' if neither."""
    if price is not None:
        local = _fmt_price(price)
        cad = price.price_cad_per_750ml
        cad_str = f"${cad:,.0f}" if cad else "-"
        text = f"{local}"
        if cheapest is not None and price is cheapest:
            text = f"[bold green]▼{text}[/bold green]"
        return text

    if url:
        return f"[link={url}]🔗[/link]"

    return "·"


def build_comparison_table(result: ComparisonResult) -> Table:
    """Build a Rich Table from a ComparisonResult.

    Compact layout: one row per product, 6 price columns.
    Rounded borders, zebra striped, green highlight for cheapest.
    """
    table = Table(
        title="Whisky Price Comparison  —  CAD per 750ml",
        box=box.ROUNDED,
        title_style="bold white",
        header_style="bold cyan",
        border_style="grey50",
        pad_edge=False,
        collapse_padding=True,
    )

    table.add_column("Product", style="bold white", overflow="fold", min_width=16, max_width=32)
    table.add_column("LCBO", justify="right", width=9, header_style="bold cyan")
    table.add_column("JD", justify="right", width=9, header_style="bold cyan")
    table.add_column("TB", justify="right", width=9, header_style="bold cyan")
    table.add_column("TWE", justify="right", width=9, header_style="bold cyan")
    table.add_column("MoM", justify="right", width=9, header_style="bold cyan")

    for i, row in enumerate(result.rows):
        row_style = ROW_ODD if i % 2 else ROW_EVEN

        name = _clean_name(row.product.name)
        product_label = f"{row.product.brand} {name}"
        if row.product.age_years:
            product_label += f" {row.product.age_years}yr"

        cheapest = row.cheapest

        table.add_row(
            product_label,
            _cell_or_link(row.lcbo_price, row.lcbo_url, cheapest),
            _cell_or_link(row.jd_best, row.jd_url, cheapest),
            _cell_or_link(row.taobao_best, row.taobao_url, cheapest),
            _cell_or_link(row.whisky_exchange, row.tw_url, cheapest),
            _cell_or_link(row.master_of_malt, row.mom_url, cheapest),
            style=row_style,
        )

    table.caption = (
        "[dim]▼ = cheapest  🔗 = clickable search link  "
        "JD=京东 TB=淘宝 TWE=WhiskyExchange MoM=MasterOfMalt[/dim]"
    )
    return table
