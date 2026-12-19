"""Shared formatting helpers for product labels, currencies, and price deltas."""

from decimal import Decimal
import re

from cask_watch.models.whiskey import Currency, PricePoint, WhiskyProduct

_STRIP_SUFFIXES = (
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
)

_AGE_IN_NAME_RE = re.compile(r"\b\d+\s*[- ]?(?:year|yr)s?\b", re.IGNORECASE)


def clean_product_name(name: str) -> str:
    """Strip verbose category suffixes from a product name."""
    for suffix in _STRIP_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)].strip()
    return name.strip()


def format_product_label(product: WhiskyProduct) -> str:
    """Build a concise English label without duplicating age (e.g. 'Glenfiddich 12 Year Old')."""
    short_name = clean_product_name(product.name)
    if short_name.lower().startswith(product.brand.lower()):
        label = short_name
    else:
        label = f"{product.brand} {short_name}"

    if product.age_years and not _AGE_IN_NAME_RE.search(label):
        label = f"{label} {product.age_years}yr"
    return label


def format_money(amount: Decimal | float, currency: Currency) -> str:
    """Format a monetary amount with its currency symbol."""
    val = Decimal(str(amount))
    match currency:
        case Currency.CNY:
            return f"¥{val:,.0f}"
        case Currency.GBP:
            return f"£{val:,.2f}"
        case Currency.EUR:
            return f"€{val:,.2f}"
        case Currency.USD:
            return f"US${val:,.2f}"
        case Currency.CAD:
            return f"${val:,.2f}"


def format_price_point(price: PricePoint | None, *, include_cad: bool = False) -> str:
    """Format a PricePoint in local currency, optionally appending normalized CAD/750ml."""
    if price is None:
        return "-"
    local = format_money(price.price_local, price.currency)
    if include_cad and price.currency != Currency.CAD and price.price_cad_per_750ml is not None:
        return f"{local} (${price.price_cad_per_750ml:,.2f})"
    return local
