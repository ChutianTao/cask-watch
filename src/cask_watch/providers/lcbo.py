"""LCBO price data provider — queries the public LCBO GraphQL API (lcbo.dev)."""

from contextlib import asynccontextmanager
import asyncio
from decimal import Decimal
import json
import re
import time
import urllib.parse

import httpx

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import Currency, PricePoint, Provider, WhiskyProduct
from cask_watch.providers.base import BaseProvider, SearchResult

LCBO_GRAPHQL_URL = "https://api.lcbo.dev/graphql"
LCBO_COVEO_URL = (
    "https://platform.cloud.coveo.com/rest/search/v2"
    "?organizationId=lcboproductionx2kwygnc"
)
LCBO_STOREFRONT_URL = "https://www.lcbo.com/en/products"
_COVEO_TOKEN_RE = re.compile(
    r"\b(xx[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b",
    re.IGNORECASE,
)
_TOKEN_TTL_SECONDS = 86400  # 24 hours
_token_lock = asyncio.Lock()
_cached_coveo_token: str | None = None


async def resolve_lcbo_coveo_token(
    http: httpx.AsyncClient,
    settings: Settings | None = None,
    *,
    force_refresh: bool = False,
) -> str | None:
    """Resolve LCBO's public storefront Coveo search token dynamically (with 24h cache)."""
    global _cached_coveo_token
    cfg = settings or Settings()
    if cfg.lcbo_coveo_token:
        return cfg.lcbo_coveo_token.strip()

    if not force_refresh and _cached_coveo_token:
        return _cached_coveo_token

    token_file = cfg.cache_dir / "lcbo_coveo_token.json"
    async with _token_lock:
        if not force_refresh and _cached_coveo_token:
            return _cached_coveo_token

        if not force_refresh and token_file.exists():
            try:
                data = json.loads(token_file.read_text(encoding="utf-8"))
                tok = data.get("token")
                ts = float(data.get("fetched_at", 0))
                if tok and (time.time() - ts) < _TOKEN_TTL_SECONDS:
                    _cached_coveo_token = str(tok)
                    return _cached_coveo_token
            except Exception:
                pass

        try:
            resp = await http.get(
                LCBO_STOREFRONT_URL,
                headers={"User-Agent": "Mozilla/5.0 (compatible; CaskWatch/0.1)"},
                follow_redirects=True,
            )
            if resp.status_code == 200:
                match = _COVEO_TOKEN_RE.search(resp.text)
                if match:
                    _cached_coveo_token = match.group(1)
                    try:
                        cfg.cache_dir.mkdir(parents=True, exist_ok=True)
                        token_file.write_text(
                            json.dumps(
                                {"token": _cached_coveo_token, "fetched_at": time.time()}
                            ),
                            encoding="utf-8",
                        )
                    except Exception:
                        pass
                    return _cached_coveo_token
        except Exception:
            pass

        return None


def build_lcbo_thumbnail_url(sku: str) -> str:
    """Derive the deterministic official LCBO AEM CDN bottle thumbnail URL from a SKU."""
    padded = sku.strip().zfill(6)
    return (
        f"https://aem.lcbo.com/content/dam/lcbo/products/"
        f"{padded[0]}/{padded[1]}/{padded[2]}/{padded[3]}/{padded}.jpg.thumb.319.319.png"
    )


def _to_float(val: object) -> float | None:
    if val is None:
        return None
    try:
        return float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _to_int(val: object) -> int | None:
    if val is None:
        return None
    try:
        return int(float(val))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def parse_coveo_price_point(
    item: dict,
    *,
    fallback_sku: str,
    fallback_name: str,
    fallback_url: str,
    fallback_volume_ml: int = 750,
) -> PricePoint | None:
    """Parse a single LCBO Coveo search result dict into a PricePoint (shared by compare & discover)."""
    raw = item.get("raw") or {}
    reg_price = _to_float(raw.get("ec_price"))
    promo_price = _to_float(raw.get("ec_promo_price"))
    final_price = _to_float(raw.get("ec_final_price"))
    offers = raw.get("lcbo_current_offer") or []
    is_on_sale = (
        ("On Sale" in offers)
        or (reg_price is not None and promo_price is not None and promo_price < reg_price)
    )
    eff = promo_price if (is_on_sale and promo_price is not None) else (final_price if final_price is not None else reg_price)
    if eff is None:
        return None

    eff_dec = Decimal(str(eff)).quantize(Decimal("0.01"))
    reg_dec = Decimal(str(reg_price)).quantize(Decimal("0.01")) if reg_price is not None else None
    note = "LCBO 实时含税价"
    if is_on_sale and reg_dec is not None and reg_dec > eff_dec:
        note = f"LCBO 促销立减 ${reg_dec - eff_dec:.2f} (原价 ${reg_dec:.2f})"

    sku = str(raw.get("permanentid") or fallback_sku).strip() or fallback_sku
    return PricePoint(
        provider=Provider.LCBO,
        product_name=(item.get("title") or fallback_name).strip(),
        product_url=item.get("clickUri") or fallback_url,
        price_local=eff_dec,
        currency=Currency.CAD,
        volume_ml=_to_int(raw.get("lcbo_unit_volume_int")) or fallback_volume_ml,
        in_stock=(
            str(raw.get("is_buyable", True)).lower() != "false"
            and str(raw.get("out_of_stock", False)).lower() != "true"
        ),
        thumbnail_url=raw.get("ec_thumbnails") or build_lcbo_thumbnail_url(sku),
        regular_price_local=reg_dec if (is_on_sale and reg_dec and reg_dec > eff_dec) else None,
        is_on_sale=is_on_sale,
        rating=_to_float(raw.get("ec_rating")),
        review_count=_to_int(raw.get("avg_reviews")),
        sell_rank_monthly=_to_int(raw.get("sell_rank_monthly")),
        source_note=note,
    )

_PRODUCT_QUERY = """
query($sku: String!) {
  products(filters: {sku: $sku}, pagination: {first: 1}) {
    edges {
      node {
        sku
        name
        priceInCents
        unitVolumeMl
        alcoholPercent
        isBuyable
        thumbnailUrl
      }
    }
  }
}
"""


class LcboProvider(BaseProvider):
    """Fetches current price, stock status, and bottle thumbnail from LCBO by SKU."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or Settings()

    @property
    def provider(self) -> Provider:
        return Provider.LCBO

    @property
    def display_name(self) -> str:
        return "LCBO (安省)"

    @property
    def short_name(self) -> str:
        return "LCBO"

    @property
    def currency(self) -> Currency:
        return Currency.CAD

    def build_search_url(self, product: WhiskyProduct) -> str:
        if product.lcbo_url:
            return product.lcbo_url
        q = urllib.parse.quote_plus(product.sku)
        return f"https://www.lcbo.com/en/catalogsearch/result/#q={q}&tab=products"

    @asynccontextmanager
    async def _get_client(self, client: httpx.AsyncClient | None):
        if client is not None:
            yield client
        else:
            async with httpx.AsyncClient(
                timeout=self._settings.provider_timeout,
                proxy=self._settings.proxy_url,
            ) as temp_client:
                yield temp_client

    async def _search_coveo(
        self,
        product: WhiskyProduct,
        http: httpx.AsyncClient,
    ) -> PricePoint | None:
        """Query LCBO's public Coveo search endpoint by SKU (includes live On-Sale promo price)."""
        try:
            token = await resolve_lcbo_coveo_token(http, self._settings)
            if not token:
                return None
            payload = {
                "aq": f'@source=="ProductsEN" AND @permanentid=="{product.sku}"',
                "numberOfResults": 1,
            }
            resp = await http.post(
                LCBO_COVEO_URL,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
            if resp.status_code in (401, 403):
                token = await resolve_lcbo_coveo_token(
                    http, self._settings, force_refresh=True
                )
                if not token:
                    return None
                resp = await http.post(
                    LCBO_COVEO_URL,
                    headers={"Authorization": f"Bearer {token}"},
                    json=payload,
                )
            if resp.status_code != 200:
                return None
            results = resp.json().get("results") or []
            if not results:
                return None
            return parse_coveo_price_point(
                results[0],
                fallback_sku=product.sku,
                fallback_name=product.name,
                fallback_url=self.build_search_url(product),
                fallback_volume_ml=product.volume_ml,
            )
        except Exception:
            return None

    async def batch_search_coveo(
        self,
        products: list[WhiskyProduct],
        http: httpx.AsyncClient,
        *,
        chunk_size: int = 45,
    ) -> dict[str, PricePoint]:
        """Batch-query LCBO Coveo search for multiple SKUs in chunked POST requests.

        Returns a mapping of `{sku: PricePoint}` for all matched SKUs. Never raises
        on network or JSON errors so missing SKUs fall back cleanly to individual
        lookup / GraphQL.
        """
        if not products:
            return {}

        try:
            token = await resolve_lcbo_coveo_token(http, self._settings)
        except Exception:
            return {}
        if not token:
            return {}

        found: dict[str, PricePoint] = {}
        step = max(1, chunk_size)
        for i in range(0, len(products), step):
            chunk = products[i : i + step]
            sku_clause = ",".join(f'"{p.sku}"' for p in chunk)
            payload = {
                "aq": f'@source=="ProductsEN" AND @permanentid==({sku_clause})',
                "numberOfResults": len(chunk),
            }
            try:
                resp = await http.post(
                    LCBO_COVEO_URL,
                    headers={"Authorization": f"Bearer {token}"},
                    json=payload,
                )
                if resp.status_code in (401, 403):
                    refreshed = await resolve_lcbo_coveo_token(
                        http, self._settings, force_refresh=True
                    )
                    if not refreshed:
                        return found
                    token = refreshed
                    resp = await http.post(
                        LCBO_COVEO_URL,
                        headers={"Authorization": f"Bearer {token}"},
                        json=payload,
                    )
                if resp.status_code != 200:
                    continue
                results = resp.json().get("results") or []
            except Exception:
                continue

            by_sku = {p.sku: p for p in chunk}
            for item in results:
                try:
                    raw = item.get("raw") or {}
                    sku = str(raw.get("permanentid") or "").strip()
                    product = by_sku.get(sku)
                    if product is None:
                        continue
                    price = parse_coveo_price_point(
                        item,
                        fallback_sku=product.sku,
                        fallback_name=product.name,
                        fallback_url=self.build_search_url(product),
                        fallback_volume_ml=product.volume_ml,
                    )
                    if price is not None:
                        found[product.sku] = price
                except Exception:
                    continue

        return found

    async def search(
        self,
        product: WhiskyProduct,
        client: httpx.AsyncClient | None = None,
        *,
        skip_coveo: bool = False,
    ) -> SearchResult:
        """Fetch LCBO price for a specific SKU (Coveo primary, GraphQL fallback)."""
        last_err = ""
        try:
            async with self._get_client(client) as http:
                if not skip_coveo:
                    coveo_price = await self._search_coveo(product, http)
                    if coveo_price is not None:
                        return SearchResult(prices=[coveo_price], errors=[])

                data = None
                for attempt in range(2):
                    resp = await http.post(
                        LCBO_GRAPHQL_URL,
                        json={"query": _PRODUCT_QUERY, "variables": {"sku": product.sku}},
                    )
                    if resp.status_code in (429, 500, 502, 503, 504):
                        last_err = f"HTTP {resp.status_code}"
                        if attempt == 0:
                            await asyncio.sleep(0.4)
                        continue
                    resp.raise_for_status()
                    payload = resp.json()
                    if "errors" in payload and payload["errors"]:
                        last_err = f"LCBO API error: {payload['errors']}"
                        if attempt == 0:
                            await asyncio.sleep(0.4)
                        continue
                    data = payload
                    break

            if data is None:
                return SearchResult(prices=[], errors=[last_err or "LCBO request failed"])

            edges = (data.get("data") or {}).get("products", {}).get("edges", [])
            if not edges:
                return SearchResult(
                    prices=[],
                    errors=[f"LCBO: SKU {product.sku} not found"],
                )

            node = edges[0]["node"]
            price_cents = node.get("priceInCents")
            if price_cents is None:
                return SearchResult(
                    prices=[],
                    errors=[f"LCBO: SKU {product.sku} missing price"],
                )

            price = PricePoint(
                provider=self.provider,
                product_name=node["name"],
                product_url=self.build_search_url(product),
                price_local=(Decimal(str(price_cents)) / Decimal("100")),
                currency=Currency.CAD,
                volume_ml=node.get("unitVolumeMl") or product.volume_ml,
                in_stock=bool(node.get("isBuyable", True)),
                thumbnail_url=node.get("thumbnailUrl") or build_lcbo_thumbnail_url(product.sku),
                source_note="LCBO 实时含税价",
            )
            return SearchResult(prices=[price], errors=[])

        except httpx.HTTPError as e:
            return SearchResult(prices=[], errors=[f"LCBO HTTP error: {e}"])
        except Exception as e:
            return SearchResult(prices=[], errors=[f"LCBO error: {e}"])

    async def health_check(self, client: httpx.AsyncClient | None = None) -> bool:
        try:
            async with self._get_client(client) as http:
                resp = await http.post(
                    LCBO_GRAPHQL_URL,
                    json={"query": _PRODUCT_QUERY, "variables": {"sku": "12385"}},
                )
                return resp.status_code == 200 and "data" in resp.json()
        except Exception:
            return False
