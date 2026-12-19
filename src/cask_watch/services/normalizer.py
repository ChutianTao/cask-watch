"""Price normalization: currency conversion, volume adjustment, and break-even math."""

from decimal import Decimal, ROUND_HALF_UP

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import Currency, PricePoint

_TWO_PLACES = Decimal("0.01")


def get_rate_to_cad(currency: Currency, settings: Settings) -> Decimal:
    """Return how many CAD 1 unit of `currency` is worth."""
    match currency:
        case Currency.CAD:
            return Decimal("1.0")
        case Currency.CNY:
            return Decimal(str(settings.rate_cny_to_cad))
        case Currency.GBP:
            return Decimal(str(settings.rate_gbp_to_cad))
        case Currency.EUR:
            return Decimal(str(settings.rate_eur_to_cad))
        case Currency.USD:
            return Decimal(str(settings.rate_usd_to_cad))


def normalize_price(
    price: PricePoint,
    settings: Settings,
    target_volume_ml: int | None = None,
) -> PricePoint:
    """Normalize a price point to CAD per standard volume (default 750ml).

    Mutates and returns the same PricePoint with `price_cad_per_750ml` set.
    """
    rate = get_rate_to_cad(price.currency, settings)
    price_cad = price.price_local * rate

    vol = price.volume_ml or settings.standard_volume_ml
    std_vol = target_volume_ml or settings.standard_volume_ml

    normalized = (price_cad / Decimal(str(vol))) * Decimal(str(std_vol))
    price.price_cad_per_750ml = normalized.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
    return price


def calculate_breakeven_local(
    cad_per_750ml: Decimal,
    target_currency: Currency,
    settings: Settings,
    target_volume_ml: int | None = None,
) -> Decimal:
    """Given an LCBO price in CAD/750ml, calculate the break-even price in `target_currency`
    for `target_volume_ml` (defaults to `settings.overseas_volume_ml`, typically 700ml).
    """
    vol = target_volume_ml or settings.overseas_volume_ml
    std_vol = settings.standard_volume_ml
    rate = get_rate_to_cad(target_currency, settings)
    if rate <= 0:
        raise ValueError(f"Invalid exchange rate for {target_currency}: {rate}")

    cad_for_target_vol = cad_per_750ml * (Decimal(str(vol)) / Decimal(str(std_vol)))
    local_amount = cad_for_target_vol / rate
    return local_amount.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
