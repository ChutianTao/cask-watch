"""Chinese actual transaction/deal price provider.

Queries public deal aggregation (`guangdiu.com/search.php`, which syndicates
verified buyer deal prices across 京东自营, 京东国际, 天猫, 天猫国际, 拼多多百亿补贴,
and 什么值得买), filters out wrong expressions/miniatures/bundles/outliers,
deduplicates reposts, and computes the median 700ml street transaction price.
"""

from contextlib import asynccontextmanager
from datetime import date, datetime
from decimal import Decimal
import html
import re
from statistics import median
import urllib.parse

import httpx

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import (
    Currency,
    DealSample,
    PricePoint,
    Provider,
    WhiskyProduct,
)
from cask_watch.providers.base import BaseProvider, SearchResult
from cask_watch.providers.links import clean_chinese_query

GUANGDIU_SEARCH_URL = "https://guangdiu.com/search.php"

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

_HARD_NON_LIQUOR_KEYWORDS = (
    "乌龙茶",
    "绿茶",
    "红茶",
    "饮料",
    "咖啡",
    "空瓶",
    "青稞酒",
    "啤酒",
    "巧克力",
)

_MINI_OR_ACCESSORY_KEYWORDS = (
    "酒杯",
    "闻香杯",
    "冰球",
    "酒版",
    "小酒版",
    "小样",
    "试饮",
    "分享瓶",
)

_GIFT_PREFIX_KEYWORDS = ("赠", "送", "附", "配", "含", "礼盒")

_TITLE_RE = re.compile(r'class="goodname"[^>]*title="([^"]+)"')
_PRICE_TAG_RE = re.compile(r'class="emphricepart"[^>]*>([^<]+)<')
_MALL_RE = re.compile(r'class="rightmallname"[^>]*>([^<]+)</a>')
_MALL_ADD_RE = re.compile(r'class="malladd"[^>]*>([^<]+)</span>')
_TIME_RE = re.compile(r'class="infotime"[^>]*>.*?<a[^>]*>([^<]+)</a>', re.DOTALL)
_DEAL_ID_RE = re.compile(r'detail\.php\?id=(\d+)')
_NUMERIC_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*元|[¥￥]\s*(\d+(?:\.\d+)?)")
_PRICE_TAIL_RE = re.compile(r"\d+(?:\.\d+)?\s*元.*$|[¥￥]\s*\d+(?:\.\d+)?.*$")
_QTY_RE = re.compile(
    r"(?:[×xX\*]\s*(\d+)\s*(?:瓶|件|盒)?|(?<!\d)(\d+)\s*瓶(?:装)?)"
)
_VOL_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ml|l|升|毫升)(?![a-zA-Z])", re.IGNORECASE)
_EXPLICIT_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")


class CnMarketProvider(BaseProvider):
    """Fetches actual reasonable transaction prices in China (median of recent deals)."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or Settings()

    @property
    def provider(self) -> Provider:
        return Provider.CN_MARKET

    @property
    def display_name(self) -> str:
        return "国内实际成交 (好价中位)"

    @property
    def short_name(self) -> str:
        return "国内成交"

    @property
    def currency(self) -> Currency:
        return Currency.CNY

    def build_search_url(self, product: WhiskyProduct) -> str:
        q = urllib.parse.quote_plus(clean_chinese_query(product))
        return f"{GUANGDIU_SEARCH_URL}?q={q}"

    @asynccontextmanager
    async def _get_client(self, client: httpx.AsyncClient | None):
        if client is not None:
            yield client
        else:
            async with httpx.AsyncClient(
                headers=_DEFAULT_HEADERS,
                timeout=self._settings.provider_timeout,
                proxy=self._settings.proxy_url,
                follow_redirects=True,
            ) as temp_client:
                yield temp_client

    async def search(
        self,
        product: WhiskyProduct,
        client: httpx.AsyncClient | None = None,
    ) -> SearchResult:
        """Fetch and aggregate recent domestic deal prices for a whisky SKU."""
        queries = [clean_chinese_query(product), *product.cn_fallback_queries]
        seen_q: set[str] = set()
        ordered_queries = [q for q in queries if q and not (q in seen_q or seen_q.add(q))]  # type: ignore[func-returns-value]

        samples: list[DealSample] = []
        primary_url = self.build_search_url(product)

        try:
            async with self._get_client(client) as http:
                for q in ordered_queries:
                    url = f"{GUANGDIU_SEARCH_URL}?q={urllib.parse.quote_plus(q)}"
                    resp = await http.get(
                        url,
                        headers=_DEFAULT_HEADERS,
                        follow_redirects=True,
                    )
                    resp.raise_for_status()
                    samples = parse_guangdiu_deals(resp.text, product)
                    if samples:
                        primary_url = url
                        break

            if not samples:
                # Fallback to curated street transaction benchmark when deal blogs have 0 recent posts
                if product.cn_ref_cny:
                    low_ref, high_ref = (
                        product.cn_ref_range_cny
                        if product.cn_ref_range_cny
                        else (product.cn_ref_cny, product.cn_ref_cny)
                    )
                    ref_point = PricePoint(
                        provider=self.provider,
                        product_name=product.name_cn or f"{product.brand} {product.name}",
                        product_url=primary_url,
                        price_local=Decimal(str(product.cn_ref_cny)),
                        currency=Currency.CNY,
                        volume_ml=self._settings.overseas_volume_ml,
                        in_stock=True,
                        price_low_local=Decimal(str(low_ref)),
                        price_high_local=Decimal(str(high_ref)),
                        sample_count=0,
                        source_note="跨境/社区参考成交价",
                        samples=[],
                    )
                    return SearchResult(prices=[ref_point], errors=[])
                return SearchResult(prices=[], errors=[])

            prices_700 = [float(s.price_cny_per_700ml) for s in samples]
            med_val = Decimal(str(round(median(prices_700))))
            low_val = Decimal(str(round(min(prices_700))))
            high_val = Decimal(str(round(max(prices_700))))

            malls = []
            for s in samples:
                base_mall = s.mall.split("·")[0].strip() if s.mall else ""
                if base_mall and base_mall not in malls:
                    malls.append(base_mall)
            mall_summary = "/".join(malls[:3]) if malls else "电商好价"

            price_point = PricePoint(
                provider=self.provider,
                product_name=product.name_cn or f"{product.brand} {product.name}",
                product_url=samples[0].url or primary_url,
                price_local=med_val,
                currency=Currency.CNY,
                volume_ml=self._settings.overseas_volume_ml,  # 700ml standard
                in_stock=True,
                price_low_local=low_val,
                price_high_local=high_val,
                sample_count=len(samples),
                source_note=f"{mall_summary} · {len(samples)}条成交中位价",
                samples=samples[:6],
            )
            return SearchResult(prices=[price_point], errors=[])

        except httpx.HTTPError as e:
            return SearchResult(prices=[], errors=[f"CN Market HTTP error: {e}"])
        except Exception as e:
            return SearchResult(prices=[], errors=[f"CN Market error: {e}"])

    async def health_check(self, client: httpx.AsyncClient | None = None) -> bool:
        try:
            async with self._get_client(client) as http:
                resp = await http.get(
                    f"{GUANGDIU_SEARCH_URL}?q=%E5%A8%81%E5%A3%AB%E5%BF%8C",
                    headers=_DEFAULT_HEADERS,
                )
                return resp.status_code == 200 and 'class="goodname"' in resp.text
        except Exception:
            return False


def parse_guangdiu_deals(raw_html: str, product: WhiskyProduct) -> list[DealSample]:
    """Parse, filter, deduplicate, and outlier-clean deal samples from Guangdiu HTML."""
    blocks = raw_html.split('<div class="gooditem')
    if len(blocks) <= 1:
        return []

    must_groups = product.cn_must or _fallback_must_groups(product)
    excludes = [ex.lower() for ex in product.cn_exclude]
    age = product.age_years

    candidates: list[DealSample] = []
    seen_keys: set[tuple[str, int]] = set()

    for block in blocks[1:]:
        m_title = _TITLE_RE.search(block)
        m_price = _PRICE_TAG_RE.search(block)
        if not m_title or not m_price:
            continue

        title = html.unescape(m_title.group(1)).strip()
        price_str = html.unescape(m_price.group(1)).strip()
        t_low = title.lower()

        # 1. Reject hard non-whisky items and multi-SKU slash umbrellas
        if any(bad in t_low for bad in _HARD_NON_LIQUOR_KEYWORDS):
            continue
        t_no_qc = t_low.replace("1/4", "")
        if "/" in t_no_qc and ("年/" in t_no_qc or "牌/" in t_no_qc):
            continue

        # Strip trailing price text before parsing bottle volume & bundle quantity
        clean_title = _PRICE_TAIL_RE.sub("", title).strip()
        clean_low = clean_title.lower()
        vols = _extract_volumes(clean_low)

        # Reject multi-bottle '+' combo kits of full bottles (e.g. 700ml+700ml, 500ml+500ml),
        # while allowing full bottle + miniature gift (e.g. 700ml+50ml).
        if "+" in clean_low and sum(1 for v, _, _ in vols if v >= 350) >= 2:
            continue

        # Reject standalone miniatures / glassware / accessories; keep full-size bottles
        # (>= 500ml) with gift-with-purchase minis or glasses.
        if _has_disqualifying_mini_or_accessory(t_low, vols):
            continue

        # 2. Match brand / expression required groups & exclusions
        if not all(any(tok.lower() in t_low for tok in grp) for grp in must_groups):
            continue
        if any(ex in t_low for ex in excludes):
            continue
        if age and not (
            f"{age}年" in t_low
            or f"{age}yo" in t_low
            or f"{age} year" in t_low
            or f"{age}-year" in t_low
        ):
            continue

        # 3. Extract deal price in CNY
        m_num = _NUMERIC_PRICE_RE.search(price_str) or _NUMERIC_PRICE_RE.search(title)
        if not m_num:
            continue
        raw_price = float(m_num.group(1) or m_num.group(2))
        if raw_price <= 0:
            continue

        qty = 1
        m_qty = _QTY_RE.search(clean_title)
        if m_qty:
            parsed_qty = int(m_qty.group(1) or m_qty.group(2))
            if 1 <= parsed_qty <= 24:
                qty = parsed_qty

        vol_ml = max((v for v, _, _ in vols), default=700)
        if vol_ml < 350 or vol_ml > 2000:
            continue

        unit_price = raw_price / qty
        price_700 = unit_price * (700.0 / vol_ml)
        if price_700 < 60.0 or price_700 > 3500.0:
            continue

        # 4. Extract mall, timestamp, and URL
        m_mall = _MALL_RE.search(block)
        m_add = _MALL_ADD_RE.search(block)
        mall = html.unescape(m_mall.group(1)).strip() if m_mall else ""
        if m_add:
            add_txt = html.unescape(m_add.group(1)).replace("\xa0", "").strip()
            if add_txt:
                mall = f"{mall}{add_txt}"

        m_time = _TIME_RE.search(block)
        pub_time = html.unescape(m_time.group(1)).strip() if m_time else ""

        m_id = _DEAL_ID_RE.search(block)
        deal_url = f"https://guangdiu.com/detail.php?id={m_id.group(1)}" if m_id else ""

        # 5. Deduplicate repeated bot reposts of the exact same store price
        dedup_key = (mall.split("·")[0], int(round(price_700)))
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        candidates.append(
            DealSample(
                title=clean_title or title,
                price_cny=Decimal(f"{unit_price:.2f}"),
                volume_ml=vol_ml,
                quantity=qty,
                price_cny_per_700ml=Decimal(f"{price_700:.2f}"),
                mall=mall,
                published_at=pub_time,
                url=deal_url,
            )
        )

    fresh = [c for c in candidates if not _is_stale_deal(c.published_at)]
    if len(fresh) >= 2:
        candidates = fresh

    return _filter_outliers(candidates)


def _extract_volumes(text: str) -> list[tuple[int, int, int]]:
    """Extract all (volume_ml, start, end) matches from a deal title."""
    vols: list[tuple[int, int, int]] = []
    for m in _VOL_RE.finditer(text):
        v_num = float(m.group(1))
        unit = m.group(2).lower()
        vol_ml = int(round(v_num * 1000)) if unit in ("l", "升") else int(round(v_num))
        vols.append((vol_ml, m.start(), m.end()))
    return vols


def _has_disqualifying_mini_or_accessory(
    title_low: str, vols: list[tuple[int, int, int]]
) -> bool:
    """Return True if miniature/accessory keywords indicate a non-full-bottle listing.

    Allows genuine full-size bottle listings (>= 500ml) that bundle a gift miniature
    or glassware (e.g. "700ml 赠50ml小酒版", "700ml 礼盒送闻香杯").
    """
    matched_positions = [
        title_low.find(kw) for kw in _MINI_OR_ACCESSORY_KEYWORDS if kw in title_low
    ]
    if not matched_positions:
        return False

    full_vols = [v for v in vols if v[0] >= 500]
    if not full_vols:
        return True

    main_vol_start = max(full_vols, key=lambda v: v[0])[1]
    for kw_pos in matched_positions:
        if kw_pos < main_vol_start:
            prefix = title_low[:kw_pos]
            if not any(g in prefix for g in _GIFT_PREFIX_KEYWORDS):
                return True
    return False


def _is_stale_deal(published_at: str, max_age_days: int = 400) -> bool:
    """Return True if published_at contains an explicit YYYY-MM-DD date older than max_age_days."""
    if not published_at:
        return False
    m = _EXPLICIT_DATE_RE.search(published_at)
    if not m:
        return False
    try:
        pub_date = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return False
    return (datetime.now().date() - pub_date).days > max_age_days


def _fallback_must_groups(product: WhiskyProduct) -> list[list[str]]:
    groups: list[list[str]] = []
    brand_tokens = [product.brand.lower()]
    if product.cn_query:
        first_cn = product.cn_query.split()[0]
        if first_cn:
            brand_tokens.append(first_cn.lower())
    groups.append(brand_tokens)
    return groups


def _filter_outliers(samples: list[DealSample]) -> list[DealSample]:
    """Remove statistical outliers (e.g. mislabeled multi-packs or bug prices) using IQR."""
    if len(samples) < 2:
        return samples

    vals = sorted(float(s.price_cny_per_700ml) for s in samples)
    med = median(vals)

    if len(samples) >= 4:
        q1 = vals[len(vals) // 4]
        q3 = vals[(len(vals) * 3) // 4]
        iqr = max(q3 - q1, med * 0.15)
        lo = max(q1 - 1.5 * iqr, med * 0.52)
        hi = min(q3 + 1.5 * iqr, med * 1.55)
    else:
        lo = med * 0.55
        hi = med * 1.55

    filtered = [s for s in samples if lo <= float(s.price_cny_per_700ml) <= hi]
    return filtered or samples
