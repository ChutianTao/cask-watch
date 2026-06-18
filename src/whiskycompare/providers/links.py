"""Link-only providers — generate search URLs without scraping.

These providers don't perform any network requests. They only provide
build_search_url() so the output includes clickable links for manual
price checking on sites that block automated access.
"""

from whiskycompare.models.whiskey import Provider, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult


class _LinkProvider(BaseProvider):
    """Provider that only generates a search URL — no actual lookups."""

    def __init__(self, provider: Provider, display_name: str, currency: str, url_template: str):
        self._provider = provider
        self._display_name = display_name
        self._currency = currency
        self._url_template = url_template

    @property
    def provider(self) -> Provider:
        return self._provider

    @property
    def display_name(self) -> str:
        return self._display_name

    @property
    def currency(self) -> str:
        return self._currency

    def _build_query(self, product: WhiskyProduct) -> str:
        name = product.name_cn or product.name
        return name.replace(" ", "+")

    def build_search_url(self, product: WhiskyProduct) -> str:
        return self._url_template.format(query=self._build_query(product))

    async def search(self, product: WhiskyProduct) -> SearchResult:
        return SearchResult(prices=[], errors=[])

    async def health_check(self) -> bool:
        return False  # no network capability


# Pre-built provider instances for the four blocked sites
jd = _LinkProvider(
    Provider.JD,
    "京东 (JD.com)",
    "CNY",
    "https://search.jd.com/Search?keyword={query}&enc=utf-8",
)

taobao = _LinkProvider(
    Provider.TAOBAO,
    "淘宝 (Taobao)",
    "CNY",
    "https://s.taobao.com/search?q={query}",
)

whisky_exchange = _LinkProvider(
    Provider.WHISKY_EXCHANGE,
    "Whisky Exchange",
    "GBP",
    "https://www.thewhiskyexchange.com/search?q={query}",
)

master_of_malt = _LinkProvider(
    Provider.MASTER_OF_MALT,
    "Master of Malt",
    "GBP",
    "https://www.masterofmalt.com/search/?q={query}",
)
