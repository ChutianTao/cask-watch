"""LCBO live whisky discovery via LCBO's public Coveo Search API.

Supports discovering currently on-sale (`On Sale`) and monthly best-selling
(`sell_rank_monthly`) 700–750ml whiskies, merging curated Chinese matching rules
from `hot_skus.json` when available and auto-generating brand/age CN queries
for newly discovered SKUs.
"""

from decimal import Decimal
import re
from typing import Literal

import httpx

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import (
    Currency,
    PricePoint,
    Provider,
    WhiskyCategory,
    WhiskyProduct,
)
from cask_watch.providers.lcbo import (
    LCBO_COVEO_URL,
    build_lcbo_thumbnail_url,
    parse_coveo_price_point,
    resolve_lcbo_coveo_token,
)

# Bayesian smoothing constants for LCBO user ratings (IMDb-style weighted rating)
LCBO_RATING_PRIOR_MEAN = 4.2
LCBO_RATING_PRIOR_WEIGHT = 15.0
HYBRID_SALE_SHARE = 25 / 40  # 25 on-sale + 15 non-promo top sellers at default limit=40
DEFAULT_MAX_PER_BRAND = 3

DiscoveryMode = Literal["hybrid", "on-sale", "top"]
VALID_DISCOVERY_MODES: tuple[DiscoveryMode, ...] = ("hybrid", "on-sale", "top")

DiscoveryCategory = Literal[
    "fine", "scotch", "single-malt", "japanese", "bourbon", "irish", "all"
]
VALID_DISCOVERY_CATEGORIES: tuple[DiscoveryCategory, ...] = (
    "fine",
    "scotch",
    "single-malt",
    "japanese",
    "bourbon",
    "irish",
    "all",
)

_CATEGORY_AQ: dict[DiscoveryCategory, str] = {
    "fine": (
        '(@ec_category=="Products|Spirits|Whisky|Scotch Whisky"'
        ' OR @ec_category=="Products|Spirits|Whisky|Japanese & International Whiskey"'
        ' OR @ec_category=="Products|Spirits|Whisky|Irish Whiskey"'
        ' OR @ec_category=="Products|Spirits|Whisky|American Whiskey")'
    ),
    "scotch": '@ec_category=="Products|Spirits|Whisky|Scotch Whisky"',
    "single-malt": '@ec_category=="Products|Spirits|Whisky|Scotch Whisky"',
    "japanese": '@ec_category=="Products|Spirits|Whisky|Japanese & International Whiskey"',
    "bourbon": '@ec_category=="Products|Spirits|Whisky|American Whiskey"',
    "irish": '@ec_category=="Products|Spirits|Whisky|Irish Whiskey"',
    "all": '@ec_category=="Products|Spirits|Whisky"',
}

# Canonical lowercase English brand/distillery key -> (Chinese primary name, aliases for cn_must)
BRAND_CN_MAP: dict[str, tuple[str, list[str]]] = {
    # Scotch Single Malt
    "glenfiddich": ("格兰菲迪", ["格兰菲迪", "glenfiddich"]),
    "glenlivet": ("格兰威特", ["格兰威特", "glenlivet"]),
    "the glenlivet": ("格兰威特", ["格兰威特", "glenlivet"]),
    "macallan": ("麦卡伦", ["麦卡伦", "macallan"]),
    "the macallan": ("麦卡伦", ["麦卡伦", "macallan"]),
    "balvenie": ("百富", ["百富", "balvenie"]),
    "the balvenie": ("百富", ["百富", "balvenie"]),
    "ardbeg": ("阿贝", ["阿贝", "雅柏", "雅伯", "ardbeg"]),
    "laphroaig": ("拉弗格", ["拉弗格", "拉佛格", "laphroaig"]),
    "lagavulin": ("乐加维林", ["乐加维林", "拉加维林", "lagavulin"]),
    "bowmore": ("波摩", ["波摩", "bowmore"]),
    "bunnahabhain": ("布纳哈本", ["布纳哈本", "bunnahabhain"]),
    "bruichladdich": ("布莱迪", ["布莱迪", "布赫拉迪", "bruichladdich"]),
    "port charlotte": ("波夏", ["波夏", "port charlotte"]),
    "caol ila": ("卡尔里拉", ["卡尔里拉", "卡奥伊拉", "caol ila"]),
    "kilchoman": ("齐侯门", ["齐侯门", "kilchoman"]),
    "talisker": ("泰斯卡", ["泰斯卡", "talisker"]),
    "highland park": ("高原骑士", ["高原骑士", "highland park"]),
    "glenmorangie": ("格兰杰", ["格兰杰", "glenmorangie"]),
    "glendronach": ("格兰多纳", ["格兰多纳", "glendronach"]),
    "glenallachie": ("格兰纳里奇", ["格兰纳里奇", "glenallachie"]),
    "aberlour": ("亚伯乐", ["亚伯乐", "aberlour"]),
    "aberfeldy": ("艾柏迪", ["艾柏迪", "aberfeldy"]),
    "dalmore": ("大摩", ["大摩", "dalmore"]),
    "the dalmore": ("大摩", ["大摩", "dalmore"]),
    "oban": ("欧本", ["欧本", "oban"]),
    "springbank": ("云顶", ["云顶", "springbank"]),
    "craigellachie": ("克莱嘉赫", ["克莱嘉赫", "craigellachie"]),
    "auchentoshan": ("欧肯特轩", ["欧肯特轩", "auchentoshan"]),
    "cragganmore": ("克拉格摩尔", ["克拉格摩尔", "cragganmore"]),
    "clynelish": ("克里尼利基", ["克里尼利基", "小猫", "clynelish"]),
    "glenfarclas": ("格兰花格", ["格兰花格", "glenfarclas"]),
    "glengoyne": ("格兰哥尼", ["格兰哥尼", "glengoyne"]),
    "tamdhu": ("坦杜", ["坦杜", "tamdhu"]),
    "deanston": ("汀思顿", ["汀思顿", "deanston"]),
    "arran": ("爱伦", ["爱伦", "arran"]),
    "benriach": ("本利亚克", ["本利亚克", "benriach"]),
    "benromach": ("本诺曼克", ["本诺曼克", "benromach"]),
    "mortlach": ("慕赫", ["慕赫", "mortlach"]),
    "cardhu": ("卡杜", ["卡杜", "cardhu"]),
    "singleton": ("苏格登", ["苏格登", "singleton"]),
    "the singleton": ("苏格登", ["苏格登", "singleton"]),
    "glenrothes": ("格兰路思", ["格兰路思", "glenrothes"]),
    "the glenrothes": ("格兰路思", ["格兰路思", "glenrothes"]),
    "jura": ("吉拉", ["吉拉", "jura"]),
    "tomatin": ("汤玛丁", ["汤玛丁", "tomatin"]),
    "dalwhinnie": ("达尔维尼", ["达尔维尼", "dalwhinnie"]),
    "old pulteney": ("富特尼", ["富特尼", "old pulteney"]),
    "scapa": ("斯卡帕", ["斯卡帕", "scapa"]),
    # Scotch Blended & Blended Malt
    "johnnie walker": ("尊尼获加", ["尊尼获加", "johnnie walker"]),
    "chivas regal": ("芝华士", ["芝华士", "chivas"]),
    "monkey shoulder": ("三只猴子", ["三只猴子", "猴子肩膀", "monkey shoulder"]),
    "dewar's": ("帝王", ["帝王", "dewar"]),
    "dewars": ("帝王", ["帝王", "dewar"]),
    "ballantine's": ("百龄坛", ["百龄坛", "ballantine"]),
    "famous grouse": ("威雀", ["威雀", "famous grouse"]),
    "royal salute": ("皇家礼炮", ["皇家礼炮", "royal salute"]),
    # Japanese / Asian
    "yamazaki": ("山崎", ["山崎", "yamazaki"]),
    "hakushu": ("白州", ["白州", "hakushu"]),
    "hibiki": ("响", ["响", "響", "hibiki"]),
    "suntory": ("三得利", ["三得利", "suntory"]),
    "toki": ("三得利季", ["三得利", "季", "toki"]),
    "nikka": ("一甲", ["一甲", "nikka"]),
    "yoichi": ("余市", ["余市", "yoichi"]),
    "miyagikyo": ("宫城峡", ["宫城峡", "miyagikyo"]),
    "kavalan": ("噶玛兰", ["噶玛兰", "kavalan"]),
    "kurayoshi": ("仓吉", ["仓吉", "kurayoshi"]),
    # Irish
    "redbreast": ("知更鸟", ["知更鸟", "redbreast"]),
    "jameson": ("尊美醇", ["尊美醇", "jameson"]),
    "bushmills": ("布什米尔斯", ["布什米尔斯", "bushmills"]),
    "teeling": ("天顶", ["天顶", "teeling"]),
    "green spot": ("绿点", ["绿点", "green spot"]),
    "yellow spot": ("黄点", ["黄点", "yellow spot"]),
    # American / Bourbon
    "maker's mark": ("美格", ["美格", "maker"]),
    "woodford reserve": ("伍德福德", ["伍德福德", "woodford"]),
    "buffalo trace": ("水牛足迹", ["水牛足迹", "野牛踪迹", "buffalo trace"]),
    "wild turkey": ("威凤凰", ["威凤凰", "wild turkey"]),
    "knob creek": ("诺布溪", ["诺布溪", "knob creek"]),
    "bulleit": ("布莱特", ["布莱特", "bulleit"]),
    "four roses": ("四玫瑰", ["四玫瑰", "four roses"]),
    "jack daniel's": ("杰克丹尼", ["杰克丹尼", "jack daniel"]),
    "jim beam": ("占边", ["占边", "jim beam"]),
    "angel's envy": ("天使之妒", ["天使之妒", "angel"]),
    "elijah craig": ("伊莱贾克雷格", ["伊莱贾", "elijah craig"]),
    # Canadian
    "crown royal": ("皇冠", ["皇冠", "crown royal"]),
    "lot no. 40": ("40号地", ["40号", "lot no"]),
    "forty creek": ("四十溪", ["四十溪", "forty creek"]),
}

_AGE_RE = re.compile(r"\b(\d{1,2})\s*(?:-?\s*year(?:\s*-?\s*old)?|yr|yo)\b", re.IGNORECASE)
_COMMON_AGES = (5, 8, 10, 12, 14, 15, 16, 18, 21, 25)

# Expression keywords that distinguish sub-expressions on Chinese deal feeds
_EXPRESSION_CN_HINTS: list[tuple[str, str, list[str]]] = [
    ("double cask", "双桶", ["双桶", "double cask"]),
    ("doublewood", "双桶", ["双桶", "doublewood"]),
    ("sherry oak", "雪莉桶", ["雪莉", "sherry"]),
    ("sherry cask", "雪莉桶", ["雪莉", "sherry"]),
    ("bourbon barrel", "波本桶", ["波本", "bourbon"]),
    ("quarter cask", "四分之一桶", ["四分之一", "夸特", "quarter"]),
    ("black label", "黑牌", ["黑牌", "黑方", "black"]),
    ("red label", "红牌", ["红牌", "红方", "red"]),
    ("green label", "绿牌", ["绿牌", "绿方", "green"]),
    ("blue label", "蓝牌", ["蓝牌", "蓝方", "blue"]),
    ("gold label", "金牌", ["金牌", "金方", "gold"]),
    ("storm", "风暴", ["风暴", "storm"]),
    ("harmony", "和风醇韵", ["和风", "harmony"]),
    ("lustau", "Lustau", ["lustau", "卢世涛"]),
    ("rare cask", "珍稀", ["珍稀", "rare"]),
]


def extract_age_years(name: str) -> int | None:
    """Extract age statement in years from an English whisky title."""
    m = _AGE_RE.search(name or "")
    if not m:
        return None
    age = int(m.group(1))
    return age if 3 <= age <= 50 else None


_NON_JAPANESE_INTL_MARKERS = (
    "indian",
    "welsh",
    "taiwan",
    "kavalan",
    "amrut",
    "penderyn",
    "swedish",
    "australian",
    "english",
    "french",
)


def infer_whisky_tags(ec_categories: list[str], title: str) -> list[str]:
    """Infer non-mutually-exclusive origin and style tags from LCBO taxonomy and title."""
    joined = " ".join(ec_categories or []).lower()
    t = (title or "").lower()
    tags: list[str] = []

    def _add(tag: str) -> None:
        if tag not in tags:
            tags.append(tag)

    # Origin / Region tags
    if "scotch" in joined or "scotch" in t:
        _add("Scotch")
    if "japanese" in t or (
        "japanese" in joined and not any(m in t for m in _NON_JAPANESE_INTL_MARKERS)
    ):
        _add("Japanese")
    if "irish" in joined or "irish" in t:
        _add("Irish")
    if "canadian" in joined or "canadian" in t:
        _add("Canadian")

    # Style / Grain tags
    if "single malt" in joined or "single malt" in t:
        _add("Single Malt")
    if "blended malt" in joined or "blended malt" in t or "pure malt" in t:
        _add("Blended Malt")
    elif "blended" in joined or "blended" in t:
        _add("Blended")
    if "bourbon" in joined or "bourbon" in t or (
        "american whiskey" in joined and "rye" not in joined and "rye" not in t
    ):
        _add("Bourbon")
    if "rye" in joined or "rye" in t:
        _add("Rye")

    if not tags:
        _add(infer_whisky_category(ec_categories, title).value)
    return tags


def infer_whisky_category(ec_categories: list[str], title: str) -> WhiskyCategory:
    """Map LCBO Coveo category taxonomy strings to WhiskyCategory."""
    joined = " ".join(ec_categories or []).lower()
    t = (title or "").lower()
    if "single malt" in joined or "single malt" in t:
        return WhiskyCategory.SINGLE_MALT
    if "blended malt" in joined or "blended malt" in t:
        return WhiskyCategory.BLENDED_MALT
    if "japanese" in joined:
        return WhiskyCategory.JAPANESE
    if "irish" in joined:
        return WhiskyCategory.IRISH
    if "bourbon" in joined or "bourbon" in t or "american whiskey" in joined:
        return WhiskyCategory.BOURBON
    if "rye" in joined or "rye" in t:
        return WhiskyCategory.RYE
    if "canadian" in joined:
        return WhiskyCategory.CANADIAN
    return WhiskyCategory.BLENDED


def _match_brand_cn(brand: str, title: str) -> tuple[str | None, list[str]]:
    b_low = (brand or "").strip().lower()
    if b_low in BRAND_CN_MAP:
        return BRAND_CN_MAP[b_low]
    # Check if any known brand key appears in brand or title (longest match first)
    haystack = f"{b_low} {(title or '').lower()}"
    for key in sorted(BRAND_CN_MAP.keys(), key=len, reverse=True):
        if key in haystack:
            return BRAND_CN_MAP[key]
    return None, []


def build_cn_matching_fields(
    brand: str,
    title: str,
    age_years: int | None,
) -> tuple[str | None, str | None, list[list[str]], list[str]]:
    """Auto-generate (name_cn, cn_query, cn_must, cn_exclude) for a newly discovered SKU."""
    cn_brand, aliases = _match_brand_cn(brand, title)
    if not cn_brand:
        return None, None, [], []

    t_low = (title or "").lower()
    expr_label = ""
    expr_must: list[str] = []
    for en_kw, cn_kw, kw_aliases in _EXPRESSION_CN_HINTS:
        if en_kw in t_low:
            expr_label = cn_kw
            expr_must = kw_aliases
            break

    age_str = f"{age_years}年" if age_years else ""
    parts = [cn_brand]
    if expr_label and expr_label not in cn_brand:
        parts.append(expr_label)
    if age_str:
        parts.append(age_str)

    name_cn = "".join(parts) + "威士忌"
    cn_query = " ".join(parts)

    cn_must: list[list[str]] = [aliases]
    if expr_must:
        cn_must.append(expr_must)

    cn_exclude: list[str] = []
    if age_years:
        for other in _COMMON_AGES:
            if other != age_years:
                cn_exclude.append(f"{other}年")

    return name_cn, cn_query, cn_must, cn_exclude


def _as_bool(val: object, default: bool = False) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes")
    return bool(val)


def _as_float(val: object) -> float | None:
    if val is None:
        return None
    try:
        return float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _as_int(val: object) -> int | None:
    if val is None:
        return None
    try:
        return int(float(val))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def bayesian_lcbo_rating(
    rating: float | None,
    review_count: int | None,
    *,
    prior_mean: float = LCBO_RATING_PRIOR_MEAN,
    prior_weight: float = LCBO_RATING_PRIOR_WEIGHT,
) -> float:
    """Shrink LCBO star ratings toward a neutral prior when review_count is small.

    Prevents a 1-review 5.0★ bottle from outranking a 300-review 4.7★ bottle,
    and avoids penalizing bottles that simply have no LCBO reviews yet.
    """
    if rating is None or review_count is None or review_count <= 0:
        return prior_mean
    r = max(0.0, min(5.0, float(rating)))
    n = float(review_count)
    return (n * r + prior_weight * prior_mean) / (n + prior_weight)


def _canonical_brand_key(item: dict) -> str:
    raw = item.get("raw") or {}
    title = (item.get("title") or "").strip()
    brand = (raw.get("ec_brand") or (title.split()[0] if title else "unknown")).strip().lower()
    if brand.startswith("the "):
        brand = brand[4:].strip()
    return brand or "unknown"


def _is_item_on_sale(item: dict) -> bool:
    raw = item.get("raw") or {}
    offers = raw.get("lcbo_current_offer") or []
    reg_price = _as_float(raw.get("ec_price"))
    promo_price = _as_float(raw.get("ec_promo_price"))
    return ("On Sale" in offers) or (
        reg_price is not None and promo_price is not None and promo_price < reg_price
    )


def _on_sale_score(item: dict) -> float:
    """Rank on-sale candidates by discount value first, then Bayesian LCBO rating, then sales rank."""
    raw = item.get("raw") or {}
    reg = _as_float(raw.get("ec_price")) or 0.0
    promo = _as_float(raw.get("ec_promo_price"))
    final = _as_float(raw.get("ec_final_price"))
    eff = promo if (promo is not None and promo < reg) else (final if final is not None else reg)
    save_cad = max(0.0, reg - eff) if reg > 0 else 0.0
    discount_pct = (save_cad / reg) if reg > 0 else 0.0

    # Discount depth: % off (e.g. 15% -> 15 pts) + capped CAD savings (e.g. $10 -> 8 pts)
    discount_score = discount_pct * 100.0 + min(save_cad, 25.0) * 0.8

    # Bayesian-smoothed LCBO rating centered at prior 4.2 (~ -6 to +6 pts)
    eff_rating = bayesian_lcbo_rating(
        _as_float(raw.get("ec_rating")),
        _as_int(raw.get("avg_reviews")),
    )
    rating_bonus = (eff_rating - LCBO_RATING_PRIOR_MEAN) * 10.0

    # Small tie-breaker for monthly sales rank (0..1 pts)
    rank = _as_int(raw.get("sell_rank_monthly"))
    rank_bonus = (1.0 / (1.0 + max(rank, 1) / 2000.0)) if (rank is not None and rank > 0) else 0.0

    return discount_score + rating_bonus + rank_bonus


def _top_seller_score(item: dict) -> float:
    """Rank non-promo top sellers by LCBO sales rank combined with Bayesian LCBO rating."""
    raw = item.get("raw") or {}
    rank = _as_int(raw.get("sell_rank_monthly"))
    rank_score = (10.0 / (1.0 + max(rank, 1) / 1500.0)) if (rank is not None and rank > 0) else 0.0

    eff_rating = bayesian_lcbo_rating(
        _as_float(raw.get("ec_rating")),
        _as_int(raw.get("avg_reviews")),
    )
    rating_bonus = (eff_rating - LCBO_RATING_PRIOR_MEAN) * 8.0

    return rank_score + rating_bonus


def _sanitize_brand(raw_brand: str, title: str) -> str:
    """Guard against occasional mismatched LCBO ec_brand metadata (e.g. 'Tito\\'S' on Glenlivet)."""
    brand = (raw_brand or "").strip()
    t_low = (title or "").lower()
    if brand and brand.lower().removeprefix("the ") in t_low:
        return brand
    # If raw ec_brand does not appear in title at all, try matching a known brand from title
    for key in sorted(BRAND_CN_MAP.keys(), key=len, reverse=True):
        if key in t_low:
            return key.title()
    return brand or (title.split()[0] if title else "Unknown")


def coveo_item_to_product_and_price(
    item: dict,
    curated_by_sku: dict[str, WhiskyProduct] | None = None,
    source_tag: str = "discovered",
) -> tuple[WhiskyProduct, PricePoint | None]:
    """Convert one Coveo search result dict into (WhiskyProduct, live LCBO PricePoint)."""
    raw = item.get("raw") or {}
    sku = str(raw.get("permanentid") or "").strip()
    title = (item.get("title") or "").strip()
    brand = _sanitize_brand(str(raw.get("ec_brand") or ""), title)
    volume_ml = _as_int(raw.get("lcbo_unit_volume_int")) or 750
    abv = _as_float(raw.get("lcbo_alcohol_percent"))
    default_url = f"https://www.lcbo.com/en/catalogsearch/result/#q={sku}&tab=products"
    click_uri = item.get("clickUri") or default_url
    thumb = raw.get("ec_thumbnails") or build_lcbo_thumbnail_url(sku)

    price_point = parse_coveo_price_point(
        item,
        fallback_sku=sku,
        fallback_name=title,
        fallback_url=default_url,
        fallback_volume_ml=volume_ml,
    )
    is_on_sale = price_point.is_on_sale if price_point is not None else _is_item_on_sale(item)
    reg_dec = price_point.regular_price_local if price_point is not None else None
    sell_rank_int = price_point.sell_rank_monthly if price_point is not None else _as_int(raw.get("sell_rank_monthly"))
    lcbo_rating = price_point.rating if price_point is not None else _as_float(raw.get("ec_rating"))
    lcbo_review_count = price_point.review_count if price_point is not None else _as_int(raw.get("avg_reviews"))

    curated = (curated_by_sku or {}).get(sku)
    if curated is not None:
        product = curated.model_copy(
            update={
                "lcbo_url": click_uri or curated.lcbo_url,
                "image_url": thumb or curated.image_url,
                "volume_ml": volume_ml or curated.volume_ml,
                "lcbo_on_sale": is_on_sale,
                "lcbo_regular_price_cad": reg_dec if is_on_sale else None,
                "lcbo_sell_rank_monthly": sell_rank_int,
                "lcbo_rating": lcbo_rating,
                "lcbo_review_count": lcbo_review_count,
                "discovery_source": f"{source_tag}+curated",
            }
        )
    else:
        ec_cats = raw.get("ec_category_filter") or raw.get("ec_category") or []
        if isinstance(ec_cats, str):
            ec_cats = [ec_cats]
        category = infer_whisky_category(ec_cats, title)
        tags = infer_whisky_tags(ec_cats, title)
        age_years = extract_age_years(title)
        name_cn, cn_query, cn_must, cn_exclude = build_cn_matching_fields(
            brand=brand,
            title=title,
            age_years=age_years,
        )
        tasting = " ".join((raw.get("lcbo_tastingnotes") or "").split()) or None

        product = WhiskyProduct(
            sku=sku,
            brand=brand,
            name=title,
            name_cn=name_cn,
            cn_query=cn_query,
            cn_must=cn_must,
            cn_exclude=cn_exclude,
            category=category,
            tags=tags,
            age_years=age_years,
            volume_ml=volume_ml,
            abv=abv,
            image_url=thumb,
            lcbo_url=click_uri,
            buzz_sources=["LCBO-OnSale"] if is_on_sale else ["LCBO-TopSeller"],
            buzz_notes=tasting,
            tasting_notes=tasting,
            lcbo_on_sale=is_on_sale,
            lcbo_regular_price_cad=reg_dec if is_on_sale else None,
            lcbo_sell_rank_monthly=sell_rank_int,
            lcbo_rating=lcbo_rating,
            lcbo_review_count=lcbo_review_count,
            discovery_source=source_tag,
        )

    return product, price_point


async def discover_lcbo_whiskies(
    mode: DiscoveryMode = "hybrid",
    category: DiscoveryCategory = "all",
    limit: int = 40,
    min_price_cad: float = 40.0,
    max_price_cad: float = 250.0,
    curated_products: list[WhiskyProduct] | None = None,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
    max_per_brand: int = DEFAULT_MAX_PER_BRAND,
) -> tuple[list[WhiskyProduct], dict[str, PricePoint]]:
    """Query LCBO's Coveo API for live on-sale and/or top-selling 700–750ml whiskies.

    In ``hybrid`` mode, allocates ~5:3 slots between on-sale bottles (25 at limit=40,
    ranked by discount value + Bayesian LCBO rating) and non-promo top sellers
    (15 at limit=40, ranked by sales rank + Bayesian LCBO rating), capping each
    brand to ``max_per_brand`` bottles (default 3) with automatic backfill.

    Returns:
        (products, preloaded_lcbo_prices_by_sku)
    """
    if mode not in VALID_DISCOVERY_MODES:
        raise ValueError(f"Invalid discovery mode '{mode}'. Choose from {VALID_DISCOVERY_MODES}")
    if category not in VALID_DISCOVERY_CATEGORIES:
        raise ValueError(
            f"Invalid discovery category '{category}'. Choose from {VALID_DISCOVERY_CATEGORIES}"
        )

    cfg = settings or Settings()
    curated_by_sku = {p.sku: p for p in (curated_products or [])}

    base_aq = (
        f'@source=="ProductsEN"'
        f" AND {_CATEGORY_AQ[category]}"
        f" AND @lcbo_unit_volume_int>=700 AND @lcbo_unit_volume_int<=750"
        f" AND @is_buyable==true"
        f" AND @ec_final_price>={min_price_cad}"
        f" AND @ec_final_price<={max_price_cad}"
    )

    async def _fetch(http: httpx.AsyncClient, aq: str, n: int) -> list[dict]:
        token = await resolve_lcbo_coveo_token(http, cfg)
        if not token:
            raise RuntimeError("Unable to resolve LCBO storefront search token from www.lcbo.com")
        payload = {
            "aq": aq,
            "sortCriteria": "@sell_rank_monthly ascending",
            "numberOfResults": n,
        }
        resp = await http.post(
            LCBO_COVEO_URL,
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
        if resp.status_code in (401, 403):
            token = await resolve_lcbo_coveo_token(http, cfg, force_refresh=True)
            if token:
                resp = await http.post(
                    LCBO_COVEO_URL,
                    headers={"Authorization": f"Bearer {token}"},
                    json=payload,
                )
        resp.raise_for_status()
        results = resp.json().get("results") or []
        if category == "single-malt":
            results = [
                r
                for r in results
                if "single malt" in (r.get("title") or "").lower()
                or any(
                    "single malt" in c.lower()
                    for c in (r.get("raw", {}).get("ec_category_filter") or [])
                )
            ]
        return results

    # Request extra headroom for discount re-ranking, brand capping, and single-malt filtering
    fetch_mult = 2 if category == "single-malt" else 1

    owned_client = client is None
    http = client or httpx.AsyncClient(timeout=cfg.provider_timeout, proxy=cfg.proxy_url)
    try:
        sale_items: list[dict] = []
        top_items: list[dict] = []

        if mode in ("on-sale", "hybrid"):
            sale_aq = f'{base_aq} AND @lcbo_current_offer=="On Sale"'
            sale_items = await _fetch(http, sale_aq, min(100, max(60, limit * 2 * fetch_mult)))
            sale_items.sort(key=_on_sale_score, reverse=True)

        if mode in ("top", "hybrid"):
            top_aq = f"{base_aq} AND @sell_rank_monthly>0"
            raw_top = await _fetch(http, top_aq, min(120, max(80, limit * 2 * fetch_mult)))
            if mode == "hybrid":
                # Keep top-seller pool strictly non-promo in hybrid mode
                top_items = [it for it in raw_top if not _is_item_on_sale(it)]
            else:
                top_items = raw_top
            top_items.sort(key=_top_seller_score, reverse=True)
    finally:
        if owned_client:
            await http.aclose()

    products: list[WhiskyProduct] = []
    preloaded: dict[str, PricePoint] = {}
    seen: set[str] = set()
    brand_counts: dict[str, int] = {}

    def _pick(items: list[dict], tag: str, quota: int, *, enforce_brand_cap: bool) -> int:
        picked = 0
        for item in items:
            if picked >= quota or len(products) >= limit:
                break
            sku = str((item.get("raw") or {}).get("permanentid") or "").strip()
            if not sku or sku in seen:
                continue
            bkey = _canonical_brand_key(item)
            if enforce_brand_cap and max_per_brand > 0 and brand_counts.get(bkey, 0) >= max_per_brand:
                continue
            seen.add(sku)
            brand_counts[bkey] = brand_counts.get(bkey, 0) + 1
            prod, price_pt = coveo_item_to_product_and_price(
                item,
                curated_by_sku=curated_by_sku,
                source_tag=tag,
            )
            products.append(prod)
            if price_pt is not None:
                preloaded[sku] = price_pt
            picked += 1
        return picked

    if mode == "hybrid":
        sale_quota = round(limit * HYBRID_SALE_SHARE)
        top_quota = limit - sale_quota
        # Pass 1: honor 25:15 (5:3) quota with per-brand cap
        _pick(sale_items, "on-sale", sale_quota, enforce_brand_cap=True)
        _pick(top_items, "top", top_quota, enforce_brand_cap=True)
        # Pass 2: backfill any unfilled slots (e.g. fewer than 25 on-sale bottles) still with brand cap
        if len(products) < limit:
            _pick(top_items, "top", limit - len(products), enforce_brand_cap=True)
        if len(products) < limit:
            _pick(sale_items, "on-sale", limit - len(products), enforce_brand_cap=True)
        # Pass 3: relax brand cap only if still under limit (e.g. narrow category)
        if len(products) < limit:
            _pick(sale_items, "on-sale", limit - len(products), enforce_brand_cap=False)
        if len(products) < limit:
            _pick(top_items, "top", limit - len(products), enforce_brand_cap=False)
    elif mode == "on-sale":
        _pick(sale_items, "on-sale", limit, enforce_brand_cap=True)
        if len(products) < limit:
            _pick(sale_items, "on-sale", limit - len(products), enforce_brand_cap=False)
    else:
        _pick(top_items, "top", limit, enforce_brand_cap=True)
        if len(products) < limit:
            _pick(top_items, "top", limit - len(products), enforce_brand_cap=False)

    return products, preloaded
