"""Link-only providers — generate properly encoded search URLs without scraping.

Chinese platforms use Chinese product queries (`cn_query` / `name_cn`),
while overseas English platforms use `brand + cleaned English name`.
"""

import urllib.parse

import httpx

from cask_watch.models.whiskey import Currency, Provider, WhiskyProduct
from cask_watch.providers.base import BaseProvider, SearchResult

_STRIP_SUFFIXES = (
    " Single Malt Scotch Whisky",
    " Single Malt Scotch Whiskey",
    " Single Malt Whisky",
    " Single Malt Whiskey",
    " Blended Scotch Whisky",
    " Blended Malt Scotch Whisky",
    " Blended Japanese Whisky",
    " Blended Malt",
    " Scotch Whisky",
    " Irish Whiskey",
    " Canadian Whisky",
    " Japanese Whisky",
)


def clean_english_query(product: WhiskyProduct) -> str:
    """Build a concise English search query (brand + expression name)."""
    name = product.name
    for suffix in _STRIP_SUFFIXES:
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    if name.lower().startswith(product.brand.lower()):
        return name.strip()
    return f"{product.brand} {name}".strip()


def clean_chinese_query(product: WhiskyProduct) -> str:
    """Build a concise Chinese search query for domestic platforms."""
    if product.cn_query:
        return product.cn_query.strip()
    if product.name_cn:
        return product.name_cn.strip()
    return clean_english_query(product)


class LinkProvider(BaseProvider):
    """Provider that generates a properly encoded search URL for manual lookup."""

    def __init__(
        self,
        provider: Provider,
        display_name: str,
        short_name: str,
        currency: Currency,
        url_template: str,
        *,
        use_chinese: bool = False,
    ):
        self._provider = provider
        self._display_name = display_name
        self._short_name = short_name
        self._currency = currency
        self._url_template = url_template
        self._use_chinese = use_chinese

    @property
    def provider(self) -> Provider:
        return self._provider

    @property
    def display_name(self) -> str:
        return self._display_name

    @property
    def short_name(self) -> str:
        return self._short_name

    @property
    def currency(self) -> Currency:
        return self._currency

    @property
    def is_live_price_provider(self) -> bool:
        return False

    def build_search_url(self, product: WhiskyProduct) -> str:
        raw_query = (
            clean_chinese_query(product)
            if self._use_chinese
            else clean_english_query(product)
        )
        encoded = urllib.parse.quote_plus(raw_query)
        return self._url_template.format(query=encoded)

    async def search(
        self,
        product: WhiskyProduct,
        client: httpx.AsyncClient | None = None,
    ) -> SearchResult:
        return SearchResult(prices=[], errors=[])


# Pre-built link providers
jd = LinkProvider(
    Provider.JD,
    "京东 (JD.com)",
    "京东",
    Currency.CNY,
    "https://search.jd.com/Search?keyword={query}&enc=utf-8",
    use_chinese=True,
)

taobao = LinkProvider(
    Provider.TAOBAO,
    "淘宝 / 天猫",
    "淘宝",
    Currency.CNY,
    "https://s.taobao.com/search?q={query}",
    use_chinese=True,
)

smzdm = LinkProvider(
    Provider.SMZDM,
    "什么值得买 (好价)",
    "值得买",
    Currency.CNY,
    "https://search.smzdm.com/?c=faxian&s={query}",
    use_chinese=True,
)

whisky_exchange = LinkProvider(
    Provider.WHISKY_EXCHANGE,
    "The Whisky Exchange",
    "TWE",
    Currency.GBP,
    "https://www.thewhiskyexchange.com/search?q={query}",
    use_chinese=False,
)

master_of_malt = LinkProvider(
    Provider.MASTER_OF_MALT,
    "Master of Malt",
    "MoM",
    Currency.GBP,
    "https://www.masterofmalt.com/search/?q={query}",
    use_chinese=False,
)
