"""Unit tests for LCBO Coveo live discovery, auto CN query builder, and curated SKU list."""

from decimal import Decimal
import json
from pathlib import Path

import httpx
import pytest

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import Currency, PricePoint, Provider, WhiskyCategory, WhiskyProduct
import cask_watch.providers.lcbo as lcbo_mod
from cask_watch.providers.lcbo import resolve_lcbo_coveo_token
from cask_watch.services.discovery import (
    LCBO_RATING_PRIOR_MEAN,
    bayesian_lcbo_rating,
    build_cn_matching_fields,
    coveo_item_to_product_and_price,
    discover_lcbo_whiskies,
    extract_age_years,
    infer_whisky_category,
    infer_whisky_tags,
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


def test_infer_whisky_tags():
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|Scotch Whisky|Islay Single Malt Scotch Whisky"],
        "Bowmore 12 Year Old Islay Single Malt Scotch Whisky",
    ) == ["Scotch", "Single Malt"]
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|Canadian Whisky"],
        "Lot No. 40 Dark Oak Canadian Rye Whisky",
    ) == ["Canadian", "Rye"]
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|Canadian Whisky"],
        "Reifel Rye Whisky",
    ) == ["Canadian", "Rye"]
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|Canadian Whisky"],
        "Red Bank Whisky",
    ) == ["Canadian"]
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|Japanese & International Whiskey"],
        "Nikka Miyagikyo Single Malt Whisky",
    ) == ["Japanese", "Single Malt"]
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|Japanese & International Whiskey"],
        "Kavalan Solist Single Malt Whisky",
    ) == ["Single Malt"]
    assert infer_whisky_tags(
        ["Products|Spirits|Whisky|American Whiskey"],
        "Bulleit 95 Rye Whiskey",
    ) == ["Rye"]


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
async def test_discover_lcbo_whiskies_hybrid_dedup_and_single_malt_filter(tmp_path):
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

    fake_tok = "x" * 2 + "-".join(["a" * 8, "b" * 4, "c" * 4, "d" * 4, "e" * 12])
    lcbo_mod._cached_coveo_token = None

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, text=f'<script>window.token="{fake_tok}";</script>')
        assert request.headers.get("Authorization") == f"Bearer {fake_tok}"
        body = json.loads(request.content.decode("utf-8"))
        if "On Sale" in body.get("aq", ""):
            return httpx.Response(200, json=sale_payload)
        return httpx.Response(200, json=top_payload)

    cfg = Settings(cache_dir=tmp_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        products, preloaded = await discover_lcbo_whiskies(
            mode="hybrid",
            category="single-malt",
            limit=10,
            settings=cfg,
            client=client,
        )

    assert [p.sku for p in products] == ["330803", "10831"]
    assert products[0].name_cn == "波摩12年威士忌"
    assert products[0].lcbo_on_sale is True
    assert "330803" in preloaded and preloaded["330803"].price_local == Decimal("65.95")
    assert "10831" in preloaded and preloaded["10831"].price_local == Decimal("102.95")


@pytest.mark.asyncio
async def test_resolve_lcbo_coveo_token_caches_and_rotates(tmp_path):
    tok1 = "x" * 2 + "-".join(["1" * 8, "2" * 4, "3" * 4, "4" * 4, "5" * 12])
    tok2 = "x" * 2 + "-".join(["9" * 8, "8" * 4, "7" * 4, "6" * 4, "a" * 12])
    lcbo_mod._cached_coveo_token = None
    calls = 0

    def _handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        cur = tok1 if calls == 1 else tok2
        return httpx.Response(200, text=f'{{"accessToken":"{cur}"}}')

    cfg = Settings(cache_dir=tmp_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        resolved1 = await resolve_lcbo_coveo_token(client, cfg)
        assert resolved1 == tok1
        assert calls == 1

        # Second call hits memory/disk cache without network request
        lcbo_mod._cached_coveo_token = None
        resolved_cached = await resolve_lcbo_coveo_token(client, cfg)
        assert resolved_cached == tok1
        assert calls == 1

        # force_refresh bypasses cache and picks up rotated token
        resolved2 = await resolve_lcbo_coveo_token(client, cfg, force_refresh=True)
        assert resolved2 == tok2
        assert calls == 2
    lcbo_mod._cached_coveo_token = None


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
    assert all(p.cn_ref_cny is not None and p.cn_ref_range_cny is not None for p in products)
    assert all("buzz_notes" not in item for item in raw)


def test_bayesian_lcbo_rating_shrinks_low_review_counts():
    assert bayesian_lcbo_rating(None, None) == pytest.approx(LCBO_RATING_PRIOR_MEAN)
    assert bayesian_lcbo_rating(5.0, 0) == pytest.approx(LCBO_RATING_PRIOR_MEAN)

    one_five_star = bayesian_lcbo_rating(5.0, 1)
    well_reviewed_good = bayesian_lcbo_rating(4.6, 100)
    well_reviewed_poor = bayesian_lcbo_rating(3.5, 100)

    assert one_five_star < 4.3
    assert well_reviewed_good > one_five_star
    assert well_reviewed_poor < 3.7


@pytest.mark.asyncio
async def test_hybrid_quota_discount_ranking_and_brand_cap():
    def _mk_item(
        sku: str,
        brand: str,
        reg: float,
        final: float,
        *,
        on_sale: bool,
        rank: int,
        rating: float | None = 4.4,
        reviews: int | None = 50,
    ) -> dict:
        raw: dict = {
            "permanentid": sku,
            "ec_brand": brand,
            "ec_price": reg,
            "ec_final_price": final,
            "lcbo_current_offer": ["On Sale"] if on_sale else [],
            "lcbo_unit_volume_int": 750,
            "sell_rank_monthly": rank,
            "is_buyable": True,
        }
        if on_sale:
            raw["ec_promo_price"] = final
        if rating is not None:
            raw["ec_rating"] = rating
        if reviews is not None:
            raw["avg_reviews"] = reviews
        return {
            "title": f"{brand} {sku} Whisky",
            "clickUri": f"https://www.lcbo.com/en/item-{sku}",
            "raw": raw,
        }

    # 30 on-sale candidates:
    # - 5 bottles of "SpamBrand" (including "The SpamBrand" variant) with huge discount
    # - 1 deep-discount bottle ("DeepDeal", $100 -> $80, rank 3000)
    # - 1 tiny-discount bottle ("TinyPromo", $50 -> $48, rank 100)
    # - 23 normal on-sale bottles of distinct brands
    sale_results = [
        _mk_item(f"S{i}", "The SpamBrand" if i % 2 else "SpamBrand", 100.0, 75.0, on_sale=True, rank=500 + i)
        for i in range(5)
    ]
    sale_results.append(
        _mk_item("DEEP", "DeepDeal", 100.0, 80.0, on_sale=True, rank=3000, rating=4.6, reviews=80)
    )
    sale_results.append(
        _mk_item("TINY", "TinyPromo", 50.0, 48.0, on_sale=True, rank=100, rating=4.2, reviews=20)
    )
    for i in range(23):
        sale_results.append(
            _mk_item(f"OS{i}", f"SaleBrand{i}", 80.0, 70.0, on_sale=True, rank=1000 + i)
        )

    # 20 non-promo top sellers + 1 on-sale item that should be excluded from top pool
    top_results = [
        _mk_item("DUP_SALE", "DupBrand", 70.0, 60.0, on_sale=True, rank=50),
    ] + [
        _mk_item(f"T{i}", f"TopBrand{i}", 65.0, 65.0, on_sale=False, rank=200 + i * 50)
        for i in range(20)
    ]

    def _handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if "On Sale" in body.get("aq", ""):
            return httpx.Response(200, json={"results": sale_results})
        return httpx.Response(200, json={"results": top_results})

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        products, _ = await discover_lcbo_whiskies(
            mode="hybrid",
            category="all",
            limit=40,
            settings=Settings(lcbo_coveo_token="mock-token"),
            client=client,
        )

    assert len(products) == 40
    on_sale_prods = [p for p in products if p.lcbo_on_sale]
    non_sale_prods = [p for p in products if not p.lcbo_on_sale]
    assert len(on_sale_prods) == 25
    assert len(non_sale_prods) == 15

    # Brand cap: SpamBrand ("SpamBrand" + "The SpamBrand") capped to 3
    spam_hits = [p for p in products if "spambrand" in p.brand.lower()]
    assert len(spam_hits) == 3

    # Deep discount beats $2 tiny promo even though tiny promo has much better sales rank
    skus = [p.sku for p in on_sale_prods]
    assert "DEEP" in skus
    assert "TINY" not in skus
    assert "DUP_SALE" not in [p.sku for p in non_sale_prods]


def test_dirty_lcbo_brand_and_duplicate_label_cleanup():
    from cask_watch.output.formatting import format_product_label

    bogus_item = {
        "title": "The Glenlivet 14 Year Old Single Malt Scotch Whisky",
        "clickUri": "https://www.lcbo.com/en/glenlivet-14-25621",
        "raw": {
            "permanentid": "25621",
            "ec_brand": "Tito'S",
            "ec_price": 102.95,
            "ec_final_price": 102.95,
            "ec_rating": 4.5,
            "avg_reviews": 42,
            "sell_rank_monthly": 1200,
            "lcbo_unit_volume_int": 750,
            "is_buyable": True,
        },
    }
    prod, price = coveo_item_to_product_and_price(bogus_item, source_tag="top")
    assert "tito" not in prod.brand.lower()
    assert format_product_label(prod) == "The Glenlivet 14 Year Old"
    assert price is not None and price.rating == 4.5 and price.review_count == 42 and price.sell_rank_monthly == 1200

    dup_prod = WhiskyProduct(
        sku="1893",
        brand="Pike Creek Canadian",
        name="Pike Creek Double Barreled Whiskey Whisky",
        category=WhiskyCategory.CANADIAN,
    )
    assert format_product_label(dup_prod) == "Pike Creek Double Barreled Whiskey"
