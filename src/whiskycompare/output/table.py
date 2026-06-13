"""Rich table rendering for comparison results."""

from whiskycompare.models.whiskey import ComparisonResult, Currency, PricePoint

from rich.table import Table
from rich.text import Text


def _fmt_price(price: PricePoint | None) -> str:
    """Format a price for table display: '$123.45 CAD' or '-' if missing."""
    if price is None:
        return "-"
    c = price.currency.value
    if c == "CNY":
        local = f"¥{price.price_local:,.0f}"
    elif c == "GBP":
        local = f"£{price.price_local:,.2f}"
    elif c == "EUR":
        local = f"€{price.price_local:,.2f}"
    else:
        local = f"${price.price_local:,.2f}"
    return local


def _fmt_cad(price: PricePoint | None) -> str:
    """Format the normalized CAD price."""
    if price is None or price.price_cad_per_750ml is None:
        return "-"
    return f"${price.price_cad_per_750ml:,.2f}"


def build_comparison_table(result: ComparisonResult) -> Table:
    """Build a Rich Table from a ComparisonResult.

    Columns: Product | LCBO (CAD) | 京东 | 淘宝 | Whisky Exchange | Master of Malt
    Each provider cell shows local price + CAD-equivalent per 750ml.
    """
    table = Table(title="Whisky Price Comparison (CAD per 750ml equivalent)", safe_box=True)
    table.add_column("Product", style="bold", no_wrap=True)
    table.add_column("LCBO\n(local / CAD)", justify="right")
    table.add_column("京东 JD\n(CNY / CAD)", justify="right")
    table.add_column("淘宝 Taobao\n(CNY / CAD)", justify="right")
    table.add_column("Whisky Exch.\n(GBP / CAD)", justify="right")
    table.add_column("M. of Malt\n(GBP / CAD)", justify="right")

    for row in result.rows:
        product_label = f"{row.product.brand}\n{row.product.name}"
        if row.product.age_years:
            product_label += f" ({row.product.age_years}yr)"

        cheapest = row.cheapest

        def cell_with_highlight(price: PricePoint | None) -> str:
            if price is None:
                return "-"
            local = _fmt_price(price)
            cad = _fmt_cad(price)
            cell = f"{local}\n{cad} CAD"
            if cheapest is not None and price is cheapest:
                cell = f"[green]▼ {cell}[/green]"
            return cell

        table.add_row(
            product_label,
            cell_with_highlight(row.lcbo_price),
            cell_with_highlight(row.jd_best),
            cell_with_highlight(row.taobao_best),
            cell_with_highlight(row.whisky_exchange),
            cell_with_highlight(row.master_of_malt),
        )

    return table
