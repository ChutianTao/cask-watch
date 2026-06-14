"""LCBO price data provider — queries the public LCBO GraphQL API (lcbo.dev)."""

from whiskycompare.models.whiskey import Currency, PricePoint, Provider, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult

import httpx

LCBO_GRAPHQL_URL = "https://api.lcbo.dev/graphql"


class LcboProvider(BaseProvider):
    """Fetches current price and stock status from LCBO by SKU."""

    @property
    def provider(self) -> Provider:
        return Provider.LCBO

    @property
    def display_name(self) -> str:
        return "LCBO"

    @property
    def currency(self) -> str:
        return "CAD"

    def build_search_url(self, product: WhiskyProduct) -> str:
        return f"https://www.lcbo.com/en/search?q={product.sku}"

    async def search(self, product: WhiskyProduct) -> SearchResult:
        """Fetch LCBO price for a specific SKU."""
        query = """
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
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    LCBO_GRAPHQL_URL,
                    json={"query": query, "variables": {"sku": product.sku}},
                )
                resp.raise_for_status()
                data = resp.json()

            if "errors" in data:
                return SearchResult(
                    prices=[],
                    errors=[f"LCBO API error: {data['errors']}"],
                )

            edges = data.get("data", {}).get("products", {}).get("edges", [])
            if not edges:
                return SearchResult(
                    prices=[],
                    errors=[f"LCBO: SKU {product.sku} not found"],
                )

            node = edges[0]["node"]
            price = PricePoint(
                provider=self.provider,
                product_name=node["name"],
                product_url=f"https://www.lcbo.com/en/{node['name'].lower().replace(' ', '-')}",
                price_local=node["priceInCents"] / 100,
                currency=Currency.CAD,
                volume_ml=node.get("unitVolumeMl"),
                in_stock=node.get("isBuyable", True),
            )
            return SearchResult(prices=[price], errors=[])

        except httpx.HTTPError as e:
            return SearchResult(prices=[], errors=[f"LCBO HTTP error: {e}"])
        except Exception as e:
            return SearchResult(prices=[], errors=[f"LCBO error: {e}"])

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    LCBO_GRAPHQL_URL,
                    json={"query": "{ __type(name: \"Product\") { name } }"},
                )
                return resp.status_code == 200
        except Exception:
            return False
