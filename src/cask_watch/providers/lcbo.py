"""LCBO price data provider — queries the public LCBO GraphQL API (lcbo.dev)."""

from contextlib import asynccontextmanager
import asyncio
from decimal import Decimal
import urllib.parse

import httpx

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import Currency, PricePoint, Provider, WhiskyProduct
from cask_watch.providers.base import BaseProvider, SearchResult

LCBO_GRAPHQL_URL = "https://api.lcbo.dev/graphql"


def build_lcbo_thumbnail_url(sku: str) -> str:
    """Derive the deterministic official LCBO AEM CDN bottle thumbnail URL from a SKU."""
    padded = sku.strip().zfill(6)
    return (
        f"https://aem.lcbo.com/content/dam/lcbo/products/"
        f"{padded[0]}/{padded[1]}/{padded[2]}/{padded[3]}/{padded}.jpg.thumb.319.319.png"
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

    async def search(
        self,
        product: WhiskyProduct,
        client: httpx.AsyncClient | None = None,
    ) -> SearchResult:
        """Fetch LCBO price for a specific SKU (with retry on transient API errors)."""
        last_err = ""
        try:
            async with self._get_client(client) as http:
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
