"""Unit tests for search link generation, formatting, and ComparisonRow metrics."""

from decimal import Decimal
import urllib.parse

from cask_watch.models.whiskey import (
    ComparisonRow,
    Currency,
    PricePoint,
    Provider,
    WhiskyCategory,
    WhiskyProduct,
)
from cask_watch.output.formatting import format_money, format_product_label
from cask_watch.providers.lcbo import build_lcbo_thumbnail_url
from cask_watch.providers.links import finedrams, jd, master_of_malt, smzdm, taobao, whisky_exchange


def _sample_product() -> WhiskyProduct:
    return WhiskyProduct(
        sku="12385",
        brand="Glenfiddich",
        name="12 Year Old Single Malt Scotch Whisky",
        name_cn="格兰菲迪12年单一麦芽威士忌",
        cn_query="格兰菲迪 12年",
        category=WhiskyCategory.SINGLE_MALT,
        age_years=12,
    )


def test_link_providers_use_correct_language_and_url_encoding():
    p = _sample_product()

    jd_url = jd.build_search_url(p)
    tb_url = taobao.build_search_url(p)
    smzdm_url = smzdm.build_search_url(p)
    twe_url = whisky_exchange.build_search_url(p)
    mom_url = master_of_malt.build_search_url(p)
    eu_url = finedrams.build_search_url(p)

    # Chinese sites must use encoded Chinese query
    expected_cn = urllib.parse.quote_plus("格兰菲迪 12年")
    assert expected_cn in jd_url
    assert expected_cn in tb_url
    assert expected_cn in smzdm_url

    # Overseas English sites must use English brand + cleaned name, never Chinese
    expected_en = urllib.parse.quote_plus("Glenfiddich 12 Year Old")
    assert expected_en in twe_url
    assert expected_en in mom_url
    assert expected_en in eu_url
    assert "格兰菲迪" not in urllib.parse.unquote(twe_url)


def test_format_product_label_avoids_duplicate_age():
    p = _sample_product()
    assert format_product_label(p) == "Glenfiddich 12 Year Old"

    lasanta = WhiskyProduct(
        sku="241943",
        brand="Glenmorangie",
        name="Lasanta Extra Matured Highland Single Malt Scotch Whisky",
        category=WhiskyCategory.SINGLE_MALT,
        age_years=12,
    )
    assert format_product_label(lasanta).endswith("12yr")


def test_format_money_symbols():
    assert format_money(Decimal("79.95"), Currency.CAD) == "$79.95"
    assert format_money(Decimal("232"), Currency.CNY) == "¥232"
    assert format_money(Decimal("43.5"), Currency.GBP) == "£43.50"


def test_build_lcbo_thumbnail_url_pads_sku():
    assert build_lcbo_thumbnail_url("12385") == (
        "https://aem.lcbo.com/content/dam/lcbo/products/0/1/2/3/012385.jpg.thumb.319.319.png"
    )
    assert build_lcbo_thumbnail_url("560474") == (
        "https://aem.lcbo.com/content/dam/lcbo/products/5/6/0/4/560474.jpg.thumb.319.319.png"
    )


def test_comparison_row_cheapest_and_savings_pct():
    p = _sample_product()
    lcbo = PricePoint(
        provider=Provider.LCBO,
        product_name="Glenfiddich 12",
        product_url="https://lcbo.com",
        price_local=Decimal("100.00"),
        currency=Currency.CAD,
        volume_ml=750,
        price_cad_per_750ml=Decimal("100.00"),
    )
    cn = PricePoint(
        provider=Provider.CN_MARKET,
        product_name="格兰菲迪12年",
        product_url="https://guangdiu.com",
        price_local=Decimal("280"),
        currency=Currency.CNY,
        volume_ml=700,
        price_cad_per_750ml=Decimal("60.00"),
    )
    row = ComparisonRow(product=p, prices={Provider.LCBO: lcbo, Provider.CN_MARKET: cn})

    assert row.cheapest is cn
    assert row.cn_vs_lcbo_savings_pct == 40.0
    assert round(row.price_spread_pct or 0.0, 2) == 66.67
