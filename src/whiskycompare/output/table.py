"""Rich table rendering for comparison results."""

from whiskycompare.models.whiskey import ComparisonResult, PricePoint

from rich.table import Table


def _shorten(name: str, max_len: int = 42) -> str:
    """Truncate a long product name for table display."""
    if len(name) <= max_len:
        return name
    return name[:max_len - 1] + "…"


def _shorten_url(url: str | None, max_len: int = 36) -> str:
    """Truncate a long URL for table display."""
    if url is None:
        return ""
    if len(url) <= max_len:
        return url
    return url[:max_len - 1] + "…"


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


def _fmt_cad(price: PricePoint | None) -> str:
    """Format the normalized CAD price."""
    if price is None or price.price_cad_per_750ml is None:
        return "-"
    return f"${price.price_cad_per_750ml:,.2f}"


def _cell_or_link(price: PricePoint | None, url: str | None, cheapest: PricePoint | None) -> str:
    """Build a table cell: price if available, search link if not, '-' if neither."""
    if price is not None:
        local = _fmt_price(price)
        cad = _fmt_cad(price)
        text = f"{local}\n{cad}"
        if cheapest is not None and price is cheapest:
            text = f"[green]▼ {text}[/green]"
        return text

    if url:
        return f"[link={url}]🔗 View[/link]"

    return "-"


def build_comparison_table(result: ComparisonResult) -> Table:
    """Build a Rich Table from a ComparisonResult.

    Shows brand/name (with age), then price per provider.
    If a provider's price is unavailable, shows a search link instead.
    Cheapest price highlighted in green.
    """
    table = Table(
        title="Whisky Price Comparison (CAD per 750ml equivalent)",
        safe_box=True,
        highlight=True,
    )

    table.add_column("Product", style="bold", overflow="fold", min_width=25, max_width=40)
    table.add_column("LCBO", justify="right", min_width=14, max_width=18)
    table.add_column("京东", justify="right", min_width=14, max_width=18)
    table.add_column("淘宝", justify="right", min_width=14, max_width=18)
    table.add_column("Whisky\nExchange", justify="right", min_width=14, max_width=18)
    table.add_column("Master of\nMalt", justify="right", min_width=14, max_width=18)

    for row in result.rows:
        name = _shorten(row.product.name)
        product_label = f"{row.product.brand} {name}"
        if row.product.age_years:
            product_label += f" ({row.product.age_years}yr)"

        cheapest = row.cheapest

        table.add_row(
            product_label,
            _cell_or_link(row.lcbo_price, row.lcbo_url, cheapest),
            _cell_or_link(row.jd_best, row.jd_url, cheapest),
            _cell_or_link(row.taobao_best, row.taobao_url, cheapest),
            _cell_or_link(row.whisky_exchange, row.tw_url, cheapest),
            _cell_or_link(row.master_of_malt, row.mom_url, cheapest),
        )

    return table
