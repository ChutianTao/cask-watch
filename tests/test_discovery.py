"""Unit tests for LCBO Coveo live discovery, auto CN query builder, and curated SKU list."""

from decimal import Decimal
import json
from pathlib import Path

import httpx
import pytest

from cask_watch.models.whiskey import Currency, PricePoint, Provider, WhiskyCategory, WhiskyProduct
from cask_watch.services.discovery import (
    build_cn_matching_fields,
    coveo_item_to_product_and_price,
    discover_lcbo_whiskies,
    extract_age_years,
    infer_whisky_category,
)
from cask_watch.services.orchestrator import run_comparison


def test_extract_age_years():
    assert extract_age_years("Bowmore 12 Year Old Islay Single Malt Scotch Whisky") == 12
    assert extract_age_years("The Macallan Double Cask 15 yr") == 15
    assert extract_age_years("The Glenlivet 18YO Single Malt") == 18
    assert extract_age_years("Bunnahabhain 12-Year-Old Islay Single Malt") == 12
    assert extract_age_years("Monkey Shoulder Blended Malt Scotch Whisky") is None


def test_infer_whisky_category():
    assert infer_whisky_category(["Products|Spirits|Whisky|Scotch Whisky|Islay Single Malt Scotch Whisky"], "Bowmore 12") == WhiskyCategory.SINGLE_MALT
    assert infer_whisky_category(["Products|Spirits|Whisky|Japanese & International Whiskey"], "Hibiki Harmony") == WhiskyCategory.JAPANESE
    assert infer_whisky_category(["Products|Spirits|Whisky|Irish Whiskey"], "Redbreast 12") == WhiskyCategory.IRISH
    assert infer_whisky_category(["Products|Spirits|Whisky|American Whiskey"], "Maker's Mark Bourbon") == WhiskyCategory.BOURBON
    assert infer_whisky_category(["Products|Spirits|Whisky|Canadian Whisky"], "Crown Royal") == WhiskyCategory.CANADIAN


def test_build_cn_matching_fields_known_and_unknown_brands():
    name_cn, cn_query, cn_must, cn_exclude = build_cn_matching_fields(
        brand="Bowmore",
        title="Bowmore 12 Year Old Islay Single Malt Scotch Whisky",
        age_years=12,
    )
    assert name_cn == "波摩12年威士忌"
    assert cn_query == "波摩 12年"
    assert ["波摩", "bowmore"] in cn_must
    assert "15年" in cn_exclude
    assert "12年" not in cn_exclude

    name_cn2, cn_query2, cn_must2, _ = build_cn_matching_fields(
        brand="Macallan",
        title="The Macallan Double Cask 12 Year Old",
        age_years=12,
    )
    assert name_cn2 == "麦卡伦双桶12年威士忌"
    assert cn_query2 == "麦卡伦 双桶 12年"
    assert len(cn_must2) == 2

    assert build_cn_matching_fields("Obscure Local Brand", "Obscure Whisky", None) == (None, None, [], [])


def test_coveo_item_to_product_merges_curated_and_parses_promo():
    curated = WhiskyProduct(
        sku="21097",
        brand="Glenlivet",
        name="12 Year Old Single Malt Scotch Whisky",
        name_cn="格兰威特12年单一麦芽威士忌",
        cn_query="格兰威特 12年",
        cn_must=[["格兰威特", "glenlivet"]],
        cn_exclude=["15年", "18年"],
        category=WhiskyCategory.SINGLE_MALT,
        age_years=12,
    )
    coveo_item = {
        "title": "The Glenlivet 12 Year Old Single Malt Scotch Whisky",
        "clickUri": "https://www.lcbo.com/en/the-glenlivet-12-year-old-21097",
        "raw": {
            "permanentid": "21097",
            "ec_brand": "Glenlivet",
            "ec_price": 82.95,
            "ec_promo_price": 76.95,
            "ec_final_price": 76.95,
            "lcbo_current_offer": ["On Sale"],
            "lcbo_unit_volume_int": 750,
            "lcbo_alcohol_percent": 40.0,
            "sell_rank_monthly": 866,
            "is_buyable": True,
            "out_of_stock": False,
        },
    }

    prod, price = coveo_item_to_product_and_price(
        coveo_item, curated_by_sku={"21097": curated}, source_tag="on-sale"
    )
    assert prod.name_cn == "格兰威特12年单一麦芽威士忌"
    assert prod.cn_exclude == ["15年", "18年"]
    assert prod.lcbo_on_sale is True
    assert prod.lcbo_regular_price_cad == Decimal("82.95")
    assert prod.lcbo_sell_rank_monthly == 866
    assert prod.discovery_source == "on-sale+curated"

    assert price is not None
    assert price.price_local == Decimal("76.95")
    assert price.regular_price_local == Decimal("82.95")
    assert price.is_on_sale is True
    assert "促销立减 $6.00" in (price.source_note or "")


@pytest.mark.asyncio
async def test_discover_lcbo_whiskies_hybrid_dedup_and_single_malt_filter():
    sale_payload = {
        "results": [
            {
                "title": "Bowmore 12 Year Old Islay Single Malt Scotch Whisky",
                "clickUri": "https://www.lcbo.com/en/bowmore-12-330803",
                "raw": {
                    "permanentid": "330803",
                    "ec_brand": "Bowmore",
                    "ec_category_filter": ["Products|Spirits|Whisky|Scotch Whisky|Islay Single Malt Scotch Whisky"],
                    "ec_price": 75.95,
                    "ec_promo_price": 65.95,
                    "ec_final_price": 65.95,
                    "lcbo_current_offer": ["On Sale"],
                    "lcbo_unit_volume_int": 750,
                    "sell_rank_monthly": 1844,
                    "is_buyable": True,
                },
            },
            {
                "title": "Chivas Regal 12 Year Old Scotch Whisky",
                "clickUri": "https://www.lcbo.com/en/chivas-12-7617",
                "raw": {
                    "permanentid": "7617",
                    "ec_brand": "Chivas Regal",
                    "ec_category_filter": ["Products|Spirits|Whisky|Scotch Whisky|Blended Scotch Whisky"],
                    "ec_price": 64.95,
                    "ec_promo_price": 59.95,
                    "ec_final_price": 59.95,
                    "lcbo_current_offer": ["On Sale"],
                    "lcbo_unit_volume_int": 750,
                    "sell_rank_monthly": 1924,
                    "is_buyable": True,
                },
            },
        ]
    }
    top_payload = {
        "results": [
            # Duplicate SKU 330803 should be deduplicated
            sale_payload["results"][0],
            {
                "title": "Glenfiddich 14 Year Old Bourbon Barrel Reserve Single Malt",
                "clickUri": "https://www.lcbo.com/en/glenfiddich-14-10831",
                "raw": {
                    "permanentid": "10831",
                    "ec_brand": "Glenfiddich",
                    "ec_category_filter": ["Products|Spirits|Whisky|Scotch Whisky|Speyside Single Malt Scotch Whisky"],
                    "ec_price": 102.95,
                    "ec_final_price": 102.95,
                    "lcbo_current_offer": [],
                    "lcbo_unit_volume_int": 750,
                    "sell_rank_monthly": 2176,
                    "is_buyable": True,
                },
            },
        ]
    }

    def _handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if "On Sale" in body.get("aq", ""):
            return httpx.Response(200, json=sale_payload)
        return httpx.Response(200, json=top_payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        products, preloaded = await discover_lcbo_whiskies(
            mode="hybrid",
            category="single-malt",
            limit=10,
            client=client,
        )

    assert [p.sku for p in products] == ["330803", "10831"]
    assert products[0].name_cn == "波摩12年威士忌"
    assert products[0].lcbo_on_sale is True
    assert "330803" in preloaded and preloaded["330803"].price_local == Decimal("65.95")
    assert "10831" in preloaded and preloaded["10831"].price_local == Decimal("102.95")


def test_curated_hot_skus_json_is_valid_and_pruned():
    path = Path(__file__).resolve().parents[1] / "src" / "cask_watch" / "data" / "hot_skus.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    products = [WhiskyProduct(**item) for item in raw]
    skus = [p.sku for p in products]
    assert len(skus) == len(set(skus))
    core_skus = [p.sku for p in products if p.tier == "core"]
    extended_skus = [p.sku for p in products if p.tier == "extended"]
    assert len(core_skus) == 30
    assert len(extended_skus) == 60
    assert len(products) == 90
    # Verify >2x LCBO-overpriced SKUs stay out of the core list
    for removed in ("292615", "468116", "249680", "383216", "479881", "7880"):
        assert removed not in core_skus
    # Verify >2.5x SKUs are excluded from the extended list too
    for over_2_5x in ("249680", "468116", "292615"):
        assert over_2_5x not in skus
    assert all(p.tasting_notes and len(p.community_reviews) >= 2 for p in products)
