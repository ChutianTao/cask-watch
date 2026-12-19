"""Abstract base class for all price data providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import httpx

from cask_watch.models.whiskey import Currency, PricePoint, Provider, WhiskyProduct


@dataclass
class SearchResult:
    """Result from a provider search: either prices or errors."""

    prices: list[PricePoint] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class BaseProvider(ABC):
    """Every price data or search-link provider implements this interface."""

    @property
    @abstractmethod
    def provider(self) -> Provider:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable name, e.g. 'LCBO', '国内成交价'."""
        ...

    @property
    def short_name(self) -> str:
        """Compact column header label."""
        return self.display_name

    @property
    @abstractmethod
    def currency(self) -> Currency:
        """Local currency for prices on this provider."""
        ...

    @property
    def is_live_price_provider(self) -> bool:
        """Whether this provider fetches actual prices (True) or only generates search links (False)."""
        return True

    @abstractmethod
    def build_search_url(self, product: WhiskyProduct) -> str:
        """Build a human-usable search URL for a product on this provider's site."""
        ...

    @abstractmethod
    async def search(
        self,
        product: WhiskyProduct,
        client: httpx.AsyncClient | None = None,
    ) -> SearchResult:
        """Search for a whisky product and return matching price points.

        Must NOT raise on failure — return errors in SearchResult.errors.
        """
        ...

    async def health_check(self, client: httpx.AsyncClient | None = None) -> bool:
        """Check whether the provider is reachable."""
        return False
