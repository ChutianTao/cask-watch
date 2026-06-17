"""Rich table rendering for comparison results."""

from whiskycompare.models.whiskey import ComparisonResult, PricePoint

from rich import box
from rich.table import Table
from rich.style import Style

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

COLUMNS = [
    ("LCBO", "lcbo_price", "lcbo_url"),
    ("JD", "jd_best", "jd_url"),
    ("TB", "taobao_best", "taobao_url"),
    ("TWE", "whisky_exchange", "tw_url"),
    ("MoM", "master_of_malt", "mom_url"),
]


def _clean_name(name: str) -> str:
    for suffix in _STRIP_SUFFIXES:
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name


def _fmt_price(price: PricePoint | None) -> str:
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


def _any_data(result: ComparisonResult, price_attr: str, url_attr: str) -> bool:
    """Check if any row has a price or search URL for a given column."""
    for row in result.rows:
        if getattr(row, price_attr) is not None:
            return True
        if getattr(row, url_attr) is not None:
            return True
    return False


def build_comparison_table(result: ComparisonResult) -> Table:
    """Build a Rich Table — only shows columns that have data.

    Hides empty columns (no price, no link) across all rows.
    Only marks cheapest when 2+ providers have prices for a product.
    """
    # Determine which columns have content
    active = [(name, p_attr, u_attr)
              for name, p_attr, u_attr in COLUMNS
              if _any_data(result, p_attr, u_attr)]

    if not active:
        # Shouldn't happen, but fallback to LCBO
        active = [COLUMNS[0]]

    table = Table(
        title="Whisky Price Comparison  —  CAD per 750ml",
        box=box.ROUNDED,
        title_style="bold white",
        header_style="bold cyan",
        border_style="grey50",
        pad_edge=False,
        collapse_padding=True,
    )

    table.add_column("Product", style="bold white", overflow="fold",
                     min_width=16, max_width=36 + (6 - len(active)) * 6)

    for name, _, _ in active:
        table.add_column(name, justify="right", width=9, header_style="bold cyan")

    # Only show cheapest marker if 2+ price columns exist
    price_cols = sum(1 for _, p_attr, _ in active
                     if any(getattr(r, p_attr) is not None for r in result.rows))
    show_cheapest = price_cols >= 2

    for i, row in enumerate(result.rows):
        row_style = ROW_ODD if i % 2 else ROW_EVEN

        name = _clean_name(row.product.name)
        product_label = f"{row.product.brand} {name}"
        if row.product.age_years:
            product_label += f" {row.product.age_years}yr"

        cheapest = row.cheapest if show_cheapest else None

        cells = []
        for _, p_attr, u_attr in active:
            price = getattr(row, p_attr)
            url = getattr(row, u_attr)
            cells.append(_cell(price, url, cheapest))

        table.add_row(product_label, *cells, style=row_style)

    # Legend — only show if there are links
    has_links = any(
        getattr(r, u_attr) is not None
        for r in result.rows
        for _, _, u_attr in active
    )
    parts = []
    if show_cheapest:
        parts.append("▼ = cheapest")
    if has_links:
        parts.append("🔗 = search link")
    if parts:
        table.caption = "[dim]" + "  ".join(parts) + "[/dim]"

    return table


def _cell(price: PricePoint | None, url: str | None, cheapest: PricePoint | None) -> str:
    if price is not None:
        text = _fmt_price(price)
        if cheapest is not None and price is cheapest:
            text = f"[bold green]▼{text}[/bold green]"
        return text
    if url:
        return f"[link={url}]🔗[/link]"
    return "·"
