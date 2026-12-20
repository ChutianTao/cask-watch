"""Self-contained interactive HTML report generator supporting 3 distinct styles:
- `amber`: Dark Whisky Lounge / Connoisseur (diverging spread bars & tasting drawers)
- `editorial`: Clean Financial / Buyer's Arbitrage Matrix (Bloomberg/FT style, CAD/CNY switcher)
- `bento`: Visual Bottle Showcase / Bento Card Grid (Apple Bento x Spirits Boutique)
"""

import json
from typing import Literal

from cask_watch.models.whiskey import ComparisonResult, ComparisonRow, Provider
from cask_watch.output._html_templates import render_html_document
from cask_watch.output.formatting import clean_product_name, format_product_label
from cask_watch.providers.lcbo import build_lcbo_thumbnail_url

ReportStyle = Literal["amber", "editorial", "bento"]
VALID_STYLES: tuple[ReportStyle, ...] = ("amber", "editorial", "bento")


def build_report_payload(result: ComparisonResult) -> dict:
    """Serialize ComparisonResult into a clean JSON-ready dictionary for client-side interactivity."""
    items = [_serialize_row(idx, row) for idx, row in enumerate(result.rows, start=1)]
    return {
        "generated_at": result.generated_at.strftime("%Y-%m-%d %H:%M UTC"),
        "rate_cny_to_cad": round(float(result.rate_cny_to_cad), 4),
        "rate_gbp_to_cad": round(float(result.rate_gbp_to_cad), 4),
        "standard_volume_ml": 750,
        "overseas_volume_ml": 700,
        "items": items,
    }


def _serialize_row(rank: int, row: ComparisonRow) -> dict:
    p = row.product
    lcbo = row.prices.get(Provider.LCBO)
    cn = row.prices.get(Provider.CN_MARKET)

    lcbo_data = None
    if lcbo is not None:
        discount_cad = (
            float(lcbo.regular_price_local - lcbo.price_local)
            if (lcbo.is_on_sale and lcbo.regular_price_local and lcbo.regular_price_local > lcbo.price_local)
            else 0.0
        )
        lcbo_data = {
            "price_local": float(lcbo.price_local),
            "regular_price_local": float(lcbo.regular_price_local) if lcbo.regular_price_local is not None else None,
            "is_on_sale": lcbo.is_on_sale,
            "discount_cad": round(discount_cad, 2),
            "sell_rank_monthly": p.lcbo_sell_rank_monthly,
            "volume_ml": lcbo.volume_ml or p.volume_ml,
            "price_cad_750": float(lcbo.price_cad_per_750ml) if lcbo.price_cad_per_750ml is not None else None,
            "in_stock": lcbo.in_stock,
            "url": lcbo.product_url,
            "note": lcbo.source_note or "LCBO 含税价",
        }

    cn_data = None
    if cn is not None:
        cn_data = {
            "price_cny": float(cn.price_local),
            "volume_ml": cn.volume_ml or 700,
            "price_cad_750": float(cn.price_cad_per_750ml) if cn.price_cad_per_750ml is not None else None,
            "low_cny": float(cn.price_low_local) if cn.price_low_local is not None else float(cn.price_local),
            "high_cny": float(cn.price_high_local) if cn.price_high_local is not None else float(cn.price_local),
            "sample_count": cn.sample_count or 0,
            "is_reference": (cn.sample_count or 0) == 0,
            "note": cn.source_note or "国内成交中位价",
            "url": cn.product_url,
            "samples": [
                {
                    "title": s.title,
                    "price_cny": float(s.price_cny),
                    "volume_ml": s.volume_ml,
                    "quantity": s.quantity,
                    "price_700": float(s.price_cny_per_700ml),
                    "mall": s.mall or "电商",
                    "published_at": s.published_at or "",
                    "url": s.url,
                }
                for s in cn.samples
            ],
        }

    return {
        "rank": rank,
        "sku": p.sku,
        "brand": p.brand,
        "name_short": clean_product_name(p.name),
        "label_en": format_product_label(p),
        "name_cn": p.name_cn or format_product_label(p),
        "category": p.category.value,
        "age_years": p.age_years,
        "abv": p.abv,
        "volume_ml": p.volume_ml,
        "thumbnail_url": row.thumbnail_url or build_lcbo_thumbnail_url(p.sku),
        "buzz_sources": p.buzz_sources,
        "buzz_notes": p.buzz_notes or "",
        "lcbo": lcbo_data,
        "cn": cn_data,
        "links": {
            "lcbo": row.search_urls.get(Provider.LCBO, ""),
            "cn_market": row.search_urls.get(Provider.CN_MARKET, ""),
            "jd": row.search_urls.get(Provider.JD, ""),
            "taobao": row.search_urls.get(Provider.TAOBAO, ""),
            "smzdm": row.search_urls.get(Provider.SMZDM, ""),
            "twe": row.search_urls.get(Provider.WHISKY_EXCHANGE, ""),
            "mom": row.search_urls.get(Provider.MASTER_OF_MALT, ""),
        },
    }


def to_html(result: ComparisonResult, style: ReportStyle = "amber") -> str:
    """Render a standalone interactive HTML comparison report in the chosen visual style."""
    if style not in VALID_STYLES:
        raise ValueError(f"Unknown HTML report style '{style}'. Valid options: {VALID_STYLES}")

    payload = build_report_payload(result)
    # Escape `</` so embedded JSON can never prematurely close `<script>`
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return render_html_document(safe_json, style=style)
