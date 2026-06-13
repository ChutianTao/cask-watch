"""Price normalization: currency conversion and volume adjustment."""

from decimal import Decimal

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import Currency, PricePoint

# Conversion rates to CAD
_RATES = {
    Currency.CAD: Decimal("1.0"),
    Currency.CNY: None,   # loaded from settings
    Currency.GBP: None,
    Currency.EUR: None,
    Currency.USD: None,
}


def _init_rates(settings: Settings) -> None:
    _RATES[Currency.CNY] = Decimal(str(settings.rate_cny_to_cad))
    _RATES[Currency.GBP] = Decimal(str(settings.rate_gbp_to_cad))
    _RATES[Currency.EUR] = Decimal(str(settings.rate_eur_to_cad))
    _RATES[Currency.USD] = Decimal(str(settings.rate_usd_to_cad))


def normalize_price(
    price: PricePoint,
    settings: Settings,
    target_volume_ml: int | None = None,
) -> PricePoint:
    """Normalize a price point to CAD per standard volume (default 750ml).

    Mutates and returns the same PricePoint with price_cad_per_750ml set.
    """
    if _RATES[Currency.CNY] is None:
        _init_rates(settings)

    rate = _RATES[price.currency]
    price_cad = price.price_local * rate

    vol = price.volume_ml or settings.standard_volume_ml
    std_vol = target_volume_ml or settings.standard_volume_ml

    price.price_cad_per_750ml = (price_cad / Decimal(str(vol))) * Decimal(str(std_vol))
    return price
