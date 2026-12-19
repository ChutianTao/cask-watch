"""Provider registry and factory for available price/link providers."""

from typing import Optional

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import Provider
from cask_watch.providers.base import BaseProvider
from cask_watch.providers.cn_market import CnMarketProvider
from cask_watch.providers.lcbo import LcboProvider
from cask_watch.providers.links import (
    jd,
    master_of_malt,
    smzdm,
    taobao,
    whisky_exchange,
)


def build_default_providers(settings: Settings | None = None) -> list[BaseProvider]:
    """Create a fresh set of all built-in providers."""
    cfg = settings or Settings()
    return [
        LcboProvider(cfg),
        CnMarketProvider(cfg),
        jd,
        taobao,
        smzdm,
        whisky_exchange,
        master_of_malt,
    ]


class ProviderRegistry:
    """Optional registry wrapper around active provider instances."""

    _providers: dict[Provider, BaseProvider] = {}

    @classmethod
    def register(cls, provider_instance: BaseProvider) -> None:
        cls._providers[provider_instance.provider] = provider_instance

    @classmethod
    def reset(cls) -> None:
        cls._providers.clear()

    @classmethod
    def ensure_defaults(cls, settings: Settings | None = None) -> list[BaseProvider]:
        if not cls._providers:
            for p in build_default_providers(settings):
                cls.register(p)
        return cls.all()

    @classmethod
    def get(cls, name: Provider) -> Optional[BaseProvider]:
        return cls._providers.get(name)

    @classmethod
    def all(cls) -> list[BaseProvider]:
        return list(cls._providers.values())

    @classmethod
    def list_names(cls) -> list[Provider]:
        return list(cls._providers.keys())
