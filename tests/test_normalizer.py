"""Unit tests for price normalization and cross-region break-even math."""

from decimal import Decimal

import pytest

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import Currency, PricePoint, Provider
from cask_watch.services.normalizer import (
    calculate_breakeven_local,
    get_rate_to_cad,
    normalize_price,
)


def _settings(**overrides) -> Settings:
    defaults = {
        "rate_cny_to_cad": 0.20,
        "rate_gbp_to_cad": 1.80,
        "rate_eur_to_cad": 1.50,
        "rate_usd_to_cad": 1.35,
        "standard_volume_ml": 750,
        "overseas_volume_ml": 700,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_get_rate_to_cad_reads_settings_without_global_cache():
    s1 = _settings(rate_cny_to_cad=0.19)
    s2 = _settings(rate_cny_to_cad=0.22)
    assert get_rate_to_cad(Currency.CAD, s1) == Decimal("1.0")
    assert get_rate_to_cad(Currency.CNY, s1) == Decimal("0.19")
    assert get_rate_to_cad(Currency.CNY, s2) == Decimal("0.22")


def test_normalize_price_same_currency_and_volume():
    s = _settings()
    p = PricePoint(
        provider=Provider.LCBO,
        product_name="Glenfiddich 12",
        product_url="https://lcbo.com",
        price_local=Decimal("79.95"),
        currency=Currency.CAD,
        volume_ml=750,
    )
    normalize_price(p, s)
    assert p.price_cad_per_750ml == Decimal("79.95")


def test_normalize_price_cny_700ml_to_cad_750ml():
    s = _settings(rate_cny_to_cad=0.20)
    p = PricePoint(
        provider=Provider.CN_MARKET,
        product_name="格兰菲迪12年",
        product_url="https://guangdiu.com",
        price_local=Decimal("210"),
        currency=Currency.CNY,
        volume_ml=700,
    )
    normalize_price(p, s)
    # 210 * 0.20 = 42 CAD for 700ml => 42 / 700 * 750 = 45.00 CAD
    assert p.price_cad_per_750ml == Decimal("45.00")


def test_normalize_price_cad_700ml_to_750ml():
    s = _settings()
    p = PricePoint(
        provider=Provider.LCBO,
        product_name="Nikka Miyagikyo",
        product_url="https://lcbo.com",
        price_local=Decimal("94.95"),
        currency=Currency.CAD,
        volume_ml=700,
    )
    normalize_price(p, s)
    # 94.95 / 700 * 750 = 101.7321... -> 101.73
    assert p.price_cad_per_750ml == Decimal("101.73")


def test_calculate_breakeven_local_cny_and_gbp():
    s = _settings(rate_cny_to_cad=0.20, rate_gbp_to_cad=1.80)
    # $75.00 CAD for 750ml => $70.00 CAD for 700ml => ¥350.00 CNY
    be_cny = calculate_breakeven_local(Decimal("75.00"), Currency.CNY, s)
    assert be_cny == Decimal("350.00")

    # $90.00 CAD for 750ml => $84.00 CAD for 700ml => £46.67 GBP
    be_gbp = calculate_breakeven_local(Decimal("90.00"), Currency.GBP, s)
    assert be_gbp == Decimal("46.67")


def test_calculate_breakeven_invalid_rate_raises():
    s = _settings(rate_cny_to_cad=0.0)
    with pytest.raises(ValueError):
        calculate_breakeven_local(Decimal("75.00"), Currency.CNY, s)
