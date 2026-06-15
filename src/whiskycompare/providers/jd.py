"""JD.com (京东) price provider — human-paced browser search."""

import re

from whiskycompare.models.whiskey import Currency, PricePoint, Provider as ProvEnum, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult
from whiskycompare.providers._scraping_utils import human_delay, human_page, is_blocked

SEARCH_URL = "https://search.jd.com/Search?keyword={query}&enc=utf-8"


class JdProvider(BaseProvider):

    @property
    def provider(self) -> ProvEnum:
        return ProvEnum.JD

    @property
    def display_name(self) -> str:
        return "京东 (JD.com)"

    @property
    def currency(self) -> str:
        return "CNY"

    def build_search_url(self, product: WhiskyProduct) -> str:
        query = self._build_query(product)
        return SEARCH_URL.format(query=query)

    def _build_query(self, product: WhiskyProduct) -> str:
        """Build a Chinese search query from the anchor product."""
        name = product.name_cn or product.name
        # URL-encode Chinese characters by joining words
        return name.replace(" ", "+")

    async def search(self, product: WhiskyProduct) -> SearchResult:
        query = self._build_query(product)
        url = SEARCH_URL.format(query=query)

        try:
            async with human_page() as page:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if resp is None or resp.status >= 400:
                    return SearchResult(
                        prices=[],
                        errors=[f"京东: HTTP {resp.status if resp else 'unknown'}"],
                    )

                # Wait for JS-rendered prices
                await page.wait_for_timeout(5000)

                if await is_blocked(page):
                    return SearchResult(
                        prices=[],
                        errors=["京东: blocked or captcha"],
                    )

                prices = await self._extract_prices(page, product)

                if not prices:
                    return SearchResult(
                        prices=[],
                        errors=["京东: no matching products found"],
                    )

                return SearchResult(prices=prices, errors=[])

        except Exception as e:
            return SearchResult(prices=[], errors=[f"京东 error: {e}"])

    async def _extract_prices(self, page, product: WhiskyProduct) -> list[PricePoint]:
        results: list[PricePoint] = []

        # JD product cards: try multiple selectors
        cards = await page.query_selector_all(
            ".gl-item, .product-item, [class*=goods], li[data-sku]"
        )

        for card in cards[:10]:
            try:
                # Name: usually in .p-name a or .p-name em
                name_el = await card.query_selector(".p-name, .p-name a, [class*=name], [class*=title]")
                price_el = await card.query_selector(".p-price, [class*=price], [data-price]")
                link_el = await card.query_selector(".p-img a, a[href*='item.jd.com']")

                if not name_el:
                    continue

                name = (await name_el.inner_text()).strip()
                if not name or len(name) < 4:
                    continue

                # Try multiple ways to get price
                raw_price = ""
                if price_el:
                    raw_price = (await price_el.inner_text()).strip()

                # Fallback: data-price attribute
                if not raw_price or "¥" not in raw_price:
                    sku = await card.get_attribute("data-sku")
                    if sku:
                        try:
                            price_text = await page.evaluate(
                                f"document.querySelector('[data-sku=\"{sku}\"] [data-price]')?.getAttribute('data-price')"
                            )
                            if price_text:
                                raw_price = f"¥{price_text}"
                        except Exception:
                            pass

                price_match = re.search(r"¥\s*([\d,]+\.?\d*)", raw_price)
                if not price_match:
                    continue
                price_cny = float(price_match.group(1).replace(",", ""))

                href = ""
                if link_el:
                    href = await link_el.get_attribute("href") or ""
                if href and not href.startswith("http"):
                    href = f"https:{href}"

                # Volume: try to extract from name or spec
                vol_match = re.search(r"(\d+)\s*ml", name, re.IGNORECASE)
                volume_ml = int(vol_match.group(1)) if vol_match else None

                results.append(
                    PricePoint(
                        provider=self.provider,
                        product_name=name,
                        product_url=href,
                        price_local=price_cny,
                        currency=Currency.CNY,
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
                    "https://www.jd.com",
                    wait_until="domcontentloaded",
                    timeout=15000,
                )
                return resp is not None and resp.status < 400 and not await is_blocked(page)
        except Exception:
            return False
