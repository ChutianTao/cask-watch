"""Unit tests for Rich table, Markdown export, and interactive HTML Visual Gallery report."""

from decimal import Decimal
import json
import re

import pytest

from cask_watch.models.whiskey import (
    ComparisonResult,
    ComparisonRow,
    Currency,
    DealSample,
    PricePoint,
    Provider,
    WhiskyCategory,
    WhiskyProduct,
)
from cask_watch.output.export import to_markdown
from cask_watch.output.html import to_html
from cask_watch.output.table import build_comparison_table


def _sample_result() -> ComparisonResult:
    product = WhiskyProduct(
        sku="12385",
        brand="Glenfiddich",
        name="12 Year Old Single Malt Scotch Whisky",
        name_cn="格兰菲迪12年单一麦芽威士忌",
        category=WhiskyCategory.SINGLE_MALT,
        tags=["Scotch", "Single Malt"],
        age_years=12,
        volume_ml=750,
        abv=40.0,
        buzz_sources=["xiaohongshu", "reddit-r/Scotch"],
        buzz_notes="入门标杆 </script> XSS测试",
    )
    lcbo = PricePoint(
        provider=Provider.LCBO,
        product_name="Glenfiddich 12",
        product_url="https://www.lcbo.com/en/catalogsearch/result/#q=12385",
        price_local=Decimal("79.95"),
        currency=Currency.CAD,
        volume_ml=750,
        price_cad_per_750ml=Decimal("79.95"),
        in_stock=True,
    )
    cn = PricePoint(
        provider=Provider.CN_MARKET,
        product_name="格兰菲迪12年",
        product_url="https://guangdiu.com/detail.php?id=1",
        price_local=Decimal("220"),
        currency=Currency.CNY,
        volume_ml=700,
        price_cad_per_750ml=Decimal("47.14"),
        price_low_local=Decimal("189"),
        price_high_local=Decimal("250"),
        sample_count=5,
        source_note="京东/天猫 · 5条成交中位价",
        samples=[
            DealSample(
                title="格兰菲迪 12年 700ml",
                price_cny=Decimal("211.30"),
                volume_ml=700,
                quantity=1,
                price_cny_per_700ml=Decimal("211.30"),
                mall="京东·自营",
                published_at="昨天17:23",
                url="https://guangdiu.com/detail.php?id=1",
            )
        ],
    )
    row = ComparisonRow(
        product=product,
        prices={Provider.LCBO: lcbo, Provider.CN_MARKET: cn},
        search_urls={
            Provider.LCBO: lcbo.product_url,
            Provider.JD: "https://search.jd.com/Search?keyword=test",
        },
    )
    return ComparisonResult(
        rows=[row],
        rate_cny_to_cad=0.20,
        rate_gbp_to_cad=1.75,
        rate_eur_to_cad=1.50,
    )


def test_build_comparison_table_renders_without_error():
    table = build_comparison_table(_sample_result())
    assert table.row_count == 1
    assert "CAD / 750ml" in str(table.title)


def test_to_markdown_contains_prices_and_verdict():
    md = to_markdown(_sample_result())
    assert "格兰菲迪12年单一麦芽威士忌" in md
    assert "$79.95" in md
    assert "¥220" in md
    assert "国内省 41%" in md
    assert "cask-watch" in md


def test_to_html_renders_gallery_and_escapes_script_closing_tag():
    html_out = to_html(_sample_result())
    assert "CaskWatch" in html_out
    assert "data-view=" in html_out
    assert "data-focus-sku=" in html_out
    assert 'data-fx="eur"' in html_out
    assert "英淘 ≤ £" in html_out
    assert "欧淘 ≤ €" in html_out
    # Ensure raw </script> inside buzz_notes is escaped inside embedded JSON
    assert "</script> XSS测试" not in html_out

    m = re.search(
        r'<script id="whisky-data" type="application/json">(.*?)</script>',
        html_out,
        re.DOTALL,
    )
    assert m is not None
    payload = json.loads(m.group(1).replace("<\\/", "</"))
    assert len(payload["items"]) == 1
    assert payload["is_discovery"] is False
    assert payload["rate_eur_to_cad"] == 1.5
    assert payload["items"][0]["sku"] == "12385"
    assert payload["items"][0]["cn"]["price_cny"] == 220.0


def test_to_html_marks_discovery_report_to_hide_tier_scope_switch():
    base = _sample_result()
    base_row = base.rows[0]
    row_core = base_row.model_copy(
        update={
            "product": base_row.product.model_copy(
                update={
                    "tier": "core",
                    "discovery_source": "on-sale",
                    "lcbo_rating": 4.6,
                    "lcbo_review_count": 84,
                }
            )
        }
    )
    row_ext = base_row.model_copy(
        update={
            "product": base_row.product.model_copy(
                update={"sku": "99999", "tier": "extended", "discovery_source": "top+curated"}
            )
        }
    )
    disc_result = ComparisonResult(
        rows=[row_core, row_ext],
        rate_cny_to_cad=0.20,
        rate_gbp_to_cad=1.75,
    )
    html_out = to_html(disc_result)
    assert "mode-discover" in html_out
    assert "LIVE DISCOVER" in html_out
    m = re.search(
        r'<script id="whisky-data" type="application/json">(.*?)</script>',
        html_out,
        re.DOTALL,
    )
    assert m is not None
    payload = json.loads(m.group(1).replace("<\\/", "</"))
    assert payload["is_discovery"] is True
    assert payload["items"][0]["lcbo"]["rating"] == 4.6
    assert payload["items"][0]["lcbo"]["review_count"] == 84
