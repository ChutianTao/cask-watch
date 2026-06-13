"""Provider registry — discovers and manages available providers."""

from typing import Optional

from whiskycompare.models.whiskey import Provider
from whiskycompare.providers.base import BaseProvider


class ProviderRegistry:
    """Holds all registered provider instances."""

    _providers: dict[Provider, BaseProvider] = {}

    @classmethod
    def register(cls, provider_instance: BaseProvider) -> None:
        cls._providers[provider_instance.provider] = provider_instance

    @classmethod
    def get(cls, name: Provider) -> Optional[BaseProvider]:
        return cls._providers.get(name)

    @classmethod
    def all(cls) -> list[BaseProvider]:
        return list(cls._providers.values())

    @classmethod
    def list_names(cls) -> list[Provider]:
        return list(cls._providers.keys())
