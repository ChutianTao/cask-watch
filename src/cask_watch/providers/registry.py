"""Provider factory for available price/link providers."""

from cask_watch.config.settings import Settings
from cask_watch.providers.base import BaseProvider
from cask_watch.providers.cn_market import CnMarketProvider
from cask_watch.providers.lcbo import LcboProvider
from cask_watch.providers.links import (
    finedrams,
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
        finedrams,
    ]
