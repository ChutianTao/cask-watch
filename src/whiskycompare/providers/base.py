"""Abstract base class for all price data providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from whiskycompare.models.whiskey import PricePoint, Provider, WhiskyProduct


@dataclass
class SearchResult:
    """Result from a provider search: either prices or errors."""

    prices: list[PricePoint]
    errors: list[str]


class BaseProvider(ABC):
    """Every price data provider implements this interface."""

    @property
    @abstractmethod
    def provider(self) -> Provider:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable name, e.g. 'LCBO', 'Whisky Exchange'."""
        ...

    @property
    @abstractmethod
    def currency(self) -> str:
        """Local currency code for the prices returned."""
        ...

    @abstractmethod
    def build_search_url(self, product: WhiskyProduct) -> str:
        """Build a human-usable search URL for a product on this provider's site."""
        ...

    @abstractmethod
    async def search(self, product: WhiskyProduct) -> SearchResult:
        """Search for a whisky product and return matching price points.

        Must NOT raise on failure — return errors in SearchResult.errors.
        """
        ...

    @abstractmethod
    async def health_check(self) -> bool:
        """Check whether the provider is reachable."""
        ...
