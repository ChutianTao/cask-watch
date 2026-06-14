"""Whisky Exchange price provider — human-paced browser search."""

import re

from whiskycompare.models.whiskey import Currency, PricePoint, Provider as ProvEnum, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult
from whiskycompare.providers._scraping_utils import human_delay, human_page, is_blocked

SEARCH_URL = "https://www.thewhiskyexchange.com/search?q={query}"


class WhiskyExchangeProvider(BaseProvider):

    @property
    def provider(self) -> ProvEnum:
        return ProvEnum.WHISKY_EXCHANGE

    @property
    def display_name(self) -> str:
        return "Whisky Exchange"

    @property
    def currency(self) -> str:
        return "GBP"

    def build_search_url(self, product: WhiskyProduct) -> str:
        return SEARCH_URL.format(query=self._build_query(product))

    def _build_query(self, product: WhiskyProduct) -> str:
        """Build a search query from the anchor product."""
        parts = [product.brand]
        if product.age_years:
            parts.append(str(product.age_years))
        return "+".join(p.replace(" ", "+") for p in parts)

    async def search(self, product: WhiskyProduct) -> SearchResult:
        query = self._build_query(product)
        url = SEARCH_URL.format(query=query)

        try:
            async with human_page() as page:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if resp is None or resp.status >= 400:
                    return SearchResult(
                        prices=[],
                        errors=[f"Whisky Exchange: HTTP {resp.status if resp else 'unknown'}"],
                    )

                # Let the page render (products may be JS-loaded)
                await page.wait_for_timeout(4000)

                if await is_blocked(page):
                    return SearchResult(
                        prices=[],
                        errors=["Whisky Exchange: blocked (Cloudflare/captcha)"],
                    )

                # Try to find product listings
                prices = await self._extract_prices(page, product)
                return SearchResult(prices=prices, errors=[])

        except Exception as e:
            return SearchResult(prices=[], errors=[f"Whisky Exchange error: {e}"])

    async def _extract_prices(self, page, product: WhiskyProduct) -> list[PricePoint]:
        """Extract price points from the search results page."""
        results: list[PricePoint] = []

        # Product cards — try multiple possible selectors
        cards = await page.query_selector_all(
            "li.product, .product-item, [class*=productCard], [class*=product-card]"
        )
        if not cards:
            cards = await page.query_selector_all("a[href*='/p/'], a[href*='/product/']")

        for card in cards[:10]:  # max 10 results
            try:
                name_el = await card.query_selector("h2, h3, .product-name, [class*=name], a[class*=name]")
                price_el = await card.query_selector(".price, [class*=price], span[class*=price]")
                link_el = await card.query_selector("a[href]")

                if not name_el:
                    continue

                name = (await name_el.inner_text()).strip()
                raw_price = (await price_el.inner_text()).strip() if price_el else ""
                href = await link_el.get_attribute("href") if link_el else ""

                # Parse GBP price: "£45.95" or "£45.50 (inc. VAT)"
                price_match = re.search(r"£([\d,]+\.?\d*)", raw_price)
                if not price_match:
                    continue
                price_gbp = float(price_match.group(1).replace(",", ""))

                # Try to extract volume from product name
                vol_match = re.search(r"(\d+)\s*ml", name, re.IGNORECASE)
                volume_ml = int(vol_match.group(1)) if vol_match else None

                if not href.startswith("http"):
                    href = f"https://www.thewhiskyexchange.com{href}"

                results.append(
                    PricePoint(
                        provider=self.provider,
                        product_name=name,
                        product_url=href,
                        price_local=price_gbp,
                        currency=Currency.GBP,
                        volume_ml=volume_ml,
                    )
                )
            except Exception:
                continue

        return results

    async def health_check(self) -> bool:
        try:
            async with human_page() as page:
                resp = await page.goto(
                    "https://www.thewhiskyexchange.com",
                    wait_until="domcontentloaded",
                    timeout=15000,
                )
                return resp is not None and resp.status < 400 and not await is_blocked(page)
        except Exception:
            return False
