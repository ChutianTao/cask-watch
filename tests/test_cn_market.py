"""Unit tests for the Chinese real transaction deal parser and outlier filter."""

from decimal import Decimal

from cask_watch.models.whiskey import WhiskyCategory, WhiskyProduct
from cask_watch.providers.cn_market import _is_stale_deal, parse_guangdiu_deals


def _make_card(
    deal_id: str,
    title: str,
    price_text: str,
    mall: str = "京东",
    mall_add: str = "·自营",
    pub_time: str = "12-12 10:00",
) -> str:
    add_html = f'<span class="malladd">{mall_add}</span>' if mall_add else ""
    return f"""
<div class="gooditem withborder">
  <h2 class="mallandname">
    <a class="goodname" title="{title}" href="detail.php?id={deal_id}">
      {title} <span class="emphricepart">{price_text}</span>
    </a>
  </h2>
  <div class="infotime"><a href="detail.php?id={deal_id}">{pub_time}</a></div>
  <div class="rightmall">
    <a class="rightmallname" href="#">{mall}</a>{add_html}
  </div>
</div>
"""


def _glenfiddich_12() -> WhiskyProduct:
    return WhiskyProduct(
        sku="12385",
        brand="Glenfiddich",
        name="12 Year Old Single Malt Scotch Whisky",
        name_cn="格兰菲迪12年单一麦芽威士忌",
        cn_query="格兰菲迪 12年",
        cn_must=[["格兰菲迪", "glenfiddich"]],
        cn_exclude=["天使雪莉", "15年", "18年"],
        category=WhiskyCategory.SINGLE_MALT,
        age_years=12,
    )


def test_parse_guangdiu_deals_filters_variants_miniatures_and_normalizes_volume():
    product = _glenfiddich_12()
    html_doc = "".join(
        [
            # Valid 700ml single bottle
            _make_card("1001", "格兰菲迪 12年 单一麦芽威士忌 700ml 210元", "210元", "京东", "·自营"),
            # Valid 1L bottle (300 * 0.7 = 210 per 700ml, different mall so not deduped)
            _make_card("1002", "格兰菲迪 12年 单一麦芽威士忌 1L 300元", "300元", "天猫", ""),
            # Valid 2-bottle bundle (460 / 2 = 230 per 700ml)
            _make_card("1003", "格兰菲迪 12年 单一麦芽威士忌 700ml*2瓶 460元", "460元", "京东", ""),
            # Excluded special edition (天使雪莉)
            _make_card("1004", "格兰菲迪 12年 天使雪莉 700ml 320元", "320元", "天猫", ""),
            # Excluded miniature (<350ml)
            _make_card("1005", "格兰菲迪 12年 单一麦芽威士忌 200ml 75元", "75元", "京东", ""),
            # Excluded wrong age
            _make_card("1006", "格兰菲迪 15年 单一麦芽威士忌 700ml 310元", "310元", "京东", ""),
            # Excluded multi-variant slash umbrella
            _make_card("1007", "格兰菲迪 12年/15年/18年 700ml 180元", "180元", "天猫", ""),
            # Duplicate bot repost of #1001 (same mall base + same rounded 700ml price)
            _make_card("1008", "格兰菲迪 12年 单一麦芽威士忌 700ml 210元", "210元", "京东", "·自营"),
        ]
    )

    samples = parse_guangdiu_deals(html_doc, product)
    assert len(samples) == 3
    prices_700 = sorted(s.price_cny_per_700ml for s in samples)
    assert prices_700 == [Decimal("210.00"), Decimal("210.00"), Decimal("230.00")]

    # Bundle item should have quantity=2 and per-bottle price=230
    bundle = next(s for s in samples if s.quantity == 2)
    assert bundle.price_cny == Decimal("230.00")
    assert bundle.url == "https://guangdiu.com/detail.php?id=1003"


def test_parse_guangdiu_deals_rejects_non_liquor_items():
    toki = WhiskyProduct(
        sku="465484",
        brand="Suntory",
        name="Toki Blended Japanese Whisky",
        name_cn="三得利季调和威士忌",
        cn_query="三得利 季",
        cn_must=[["三得利", "suntory", "toki"], ["季", "toki"]],
        cn_exclude=["乌龙茶", "茶", "饮料"],
        category=WhiskyCategory.JAPANESE,
    )
    html_doc = "".join(
        [
            _make_card("2001", "三得利 乌龙茶 500ml*5瓶 新品特惠季 15元", "15元"),
            _make_card("2002", "SUNTORY 三得利 季 toki 调和 日本威士忌 700ml 249元", "249元"),
        ]
    )
    samples = parse_guangdiu_deals(html_doc, toki)
    assert len(samples) == 1
    assert samples[0].price_cny_per_700ml == Decimal("249.00")


def test_parse_guangdiu_deals_removes_statistical_outliers():
    product = _glenfiddich_12()
    html_doc = "".join(
        [
            _make_card("3001", "格兰菲迪 12年 700ml 200元", "200元", "京东", ""),
            _make_card("3002", "格兰菲迪 12年 700ml 215元", "215元", "天猫", ""),
            _make_card("3003", "格兰菲迪 12年 700ml 225元", "225元", "拼多多", ""),
            _make_card("3004", "格兰菲迪 12年 700ml 240元", "240元", "淘宝", ""),
            # Extreme outlier (e.g. mislabeled multi-case at 950元)
            _make_card("3005", "格兰菲迪 12年 700ml 950元", "950元", "苏宁", ""),
        ]
    )
    samples = parse_guangdiu_deals(html_doc, product)
    assert all(s.price_cny_per_700ml < Decimal("400") for s in samples)
    assert len(samples) == 4


def test_parse_guangdiu_deals_keeps_gift_with_purchase_and_rejects_standalone_minis_and_combos():
    product = _glenfiddich_12()
    html_doc = "".join(
        [
            # KEPT: full bottle + gift miniature, normalized to 700ml
            _make_card("4001", "格兰菲迪 12年 700ml 赠50ml小酒版 215元", "215元", "京东", "·自营"),
            # KEPT: full bottle + gift glassware in gift box, normalized to 700ml
            _make_card("4002", "格兰菲迪 12年 700ml 礼盒送闻香杯 220元", "220元", "天猫", ""),
            # KEPT: full bottle + 50ml mini via '+'
            _make_card("4003", "格兰菲迪 12年 700ml+50ml 225元", "225元", "拼多多", ""),
            # KEPT: gift phrase before main volume (after 礼盒/送)
            _make_card("4004", "格兰菲迪 12年 礼盒送闻香杯 700ml 230元", "230元", "淘宝", ""),
            # REJECTED: standalone miniature
            _make_card("4005", "格兰菲迪 12年 50ml 小酒版 35元", "35元", "京东", ""),
            # REJECTED: standalone glassware
            _make_card("4006", "威士忌闻香杯 29元", "29元", "天猫", ""),
            # REJECTED: glassware mentioning bottle size without gift prefix
            _make_card("4007", "格兰菲迪 12年 闻香杯 700ml款 85元", "85元", "京东", ""),
            # REJECTED: multi-bottle '+' combo kits of full bottles
            _make_card("4008", "格兰菲迪 12年 700ml+700ml 420元", "420元", "京东", ""),
            _make_card("4009", "格兰菲迪 12年 500ml+500ml 380元", "380元", "天猫", ""),
        ]
    )

    samples = parse_guangdiu_deals(html_doc, product)
    assert len(samples) == 4
    assert all(s.volume_ml == 700 for s in samples)
    prices_700 = sorted(s.price_cny_per_700ml for s in samples)
    assert prices_700 == [
        Decimal("215.00"),
        Decimal("220.00"),
        Decimal("225.00"),
        Decimal("230.00"),
    ]


def test_parse_guangdiu_deals_recency_filtering():
    assert _is_stale_deal("2023-06-01") is True
    assert _is_stale_deal("刚刚") is False
    assert _is_stale_deal("10分钟前") is False
    assert _is_stale_deal("昨天17:23") is False
    assert _is_stale_deal("12-12 10:00") is False

    product = _glenfiddich_12()

    # Case 1: >= 2 recent deals exist -> stale deal is excluded
    html_with_fresh = "".join(
        [
            _make_card("5001", "格兰菲迪 12年 700ml 210元", "210元", "京东", "", pub_time="昨天17:23"),
            _make_card("5002", "格兰菲迪 12年 700ml 220元", "220元", "天猫", "", pub_time="12-12 10:00"),
            _make_card("5003", "格兰菲迪 12年 700ml 160元", "160元", "拼多多", "", pub_time="2023-06-01"),
        ]
    )
    fresh_samples = parse_guangdiu_deals(html_with_fresh, product)
    assert len(fresh_samples) == 2
    assert all(s.published_at != "2023-06-01" for s in fresh_samples)

    # Case 2: no recent deals exist -> stale deals kept as fallback
    html_only_stale = "".join(
        [
            _make_card("5004", "格兰菲迪 12年 700ml 160元", "160元", "京东", "", pub_time="2023-06-01"),
            _make_card("5005", "格兰菲迪 12年 700ml 175元", "175元", "天猫", "", pub_time="2023-06-01"),
        ]
    )
    fallback_samples = parse_guangdiu_deals(html_only_stale, product)
    assert len(fallback_samples) == 2
    assert sorted(s.price_cny_per_700ml for s in fallback_samples) == [
        Decimal("160.00"),
        Decimal("175.00"),
    ]
