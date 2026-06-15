"""Taobao (淘宝) price provider — human-paced browser search.

Taobao is notoriously JS-heavy and often requires login. We take a
best-effort approach: try to load search results, but don't fight captchas.
"""

import re

from whiskycompare.models.whiskey import Currency, PricePoint, Provider as ProvEnum, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult
from whiskycompare.providers._scraping_utils import human_delay, human_page, is_blocked

SEARCH_URL = "https://s.taobao.com/search?q={query}"


class TaobaoProvider(BaseProvider):

    @property
    def provider(self) -> ProvEnum:
        return ProvEnum.TAOBAO

    @property
    def display_name(self) -> str:
        return "淘宝 (Taobao)"

    @property
    def currency(self) -> str:
        return "CNY"

    def build_search_url(self, product: WhiskyProduct) -> str:
        query = self._build_query(product)
        return SEARCH_URL.format(query=query)

    def _build_query(self, product: WhiskyProduct) -> str:
        name = product.name_cn or product.name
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
                        errors=[f"淘宝: HTTP {resp.status if resp else 'unknown'}"],
                    )

                # Taobao renders search results via JS — wait longer
                await page.wait_for_timeout(6000)

                if await is_blocked(page):
                    return SearchResult(
                        prices=[],
                        errors=["淘宝: blocked or captcha"],
                    )

                # Detect login wall
                login_wall = await page.query_selector("#login, .login-form, [class*=login]")
                if login_wall:
                    return SearchResult(
                        prices=[],
                        errors=["淘宝: login required"],
                    )

                prices = await self._extract_prices(page, product)

                if not prices:
                    return SearchResult(
                        prices=[],
                        errors=["淘宝: no matching products found"],
                    )

                return SearchResult(prices=prices, errors=[])

        except Exception as e:
            return SearchResult(prices=[], errors=[f"淘宝 error: {e}"])

    async def _extract_prices(self, page, product: WhiskyProduct) -> list[PricePoint]:
        results: list[PricePoint] = []

        # Taobao item cards — class names are obfuscated but structures are consistent
        cards = await page.query_selector_all(
            ".item, .goods-item, [class*=Card], div[data-category]"
        )
        if not cards:
            # Fallback: generic div with link to item detail
            cards = await page.query_selector_all(
                "a[href*='item.taobao.com'], a[href*='detail.tmall.com']"
            )

        for card in cards[:10]:
            try:
                # Try to get product name
                name_el = await card.query_selector(
                    ".title, .row-2, [class*=title], [class*=name], a[class*=title]"
                )
                if not name_el and card.tag_name == "a":
                    name_el = card  # the link itself might be the name

                if not name_el:
                    continue

                name = (await name_el.inner_text()).strip()
                if not name or len(name) < 4:
                    continue

                # Price: try multiple selectors
                price_el = await card.query_selector(
                    ".price, [class*=price], strong, .coupon-price"
                )
                if not price_el:
                    price_el = await card.query_selector("[class*=Price], [class*=money]")

                raw_price = (await price_el.inner_text()).strip() if price_el else ""

                # Taobao prices often look like "¥ 399.00" or just "399.00"
                price_match = re.search(r"[¥￥]\s*([\d,]+\.?\d*)", raw_price)
                if not price_match:
                    # Try without currency symbol
                    price_match = re.search(r"^[\d,]+\.?\d{2}$", raw_price.strip())
                if not price_match:
                    continue

                price_cny = float(price_match.group(1).replace(",", ""))

                # URL
                link_el = card if card.tag_name == "a" else await card.query_selector("a[href]")
                href = ""
                if link_el:
                    href = await link_el.get_attribute("href") or ""
                if href and not href.startswith("http"):
                    href = f"https:{href}"

                # Volume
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
                    "https://www.taobao.com",
                    wait_until="domcontentloaded",
                    timeout=15000,
                )
                return resp is not None and resp.status < 400
        except Exception:
            return False
