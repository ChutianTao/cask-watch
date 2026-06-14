"""Orchestrator: runs all providers against all SKUs and builds comparison rows."""

import asyncio
from typing import Optional

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import ComparisonResult, ComparisonRow, Provider, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult
from whiskycompare.providers.registry import ProviderRegistry
from whiskycompare.services.normalizer import normalize_price


async def _search_provider(
    provider: BaseProvider,
    product: WhiskyProduct,
    settings: Settings,
) -> SearchResult:
    """Search one provider, normalizing prices on success. Never raises."""
    try:
        result = await provider.search(product)
        for p in result.prices:
            normalize_price(p, settings)
        return result
    except Exception as e:
        return SearchResult(prices=[], errors=[str(e)])


async def run_comparison(
    products: list[WhiskyProduct],
    providers: list[Provider] | None = None,
    settings: Settings | None = None,
) -> ComparisonResult:
    """Run a full comparison: for each product, query all selected providers.

    LCBO runs concurrently (fast API), overseas providers run sequentially
    with human-paced delays to avoid triggering rate limits / blocks.
    """
    if settings is None:
        settings = Settings()

    if providers is None:
        provider_instances = ProviderRegistry.all()
    else:
        provider_instances = [
            p for p in ProviderRegistry.all() if p.provider in providers
        ]

    if not provider_instances:
        raise ValueError("No providers available")

    # Separate fast (LCBO) from human-paced (overseas, Chinese) providers
    fast = [p for p in provider_instances if p.provider == Provider.LCBO]
    slow = [p for p in provider_instances if p.provider != Provider.LCBO]

    rows: list[ComparisonRow] = []

    for product in products:
        row = ComparisonRow(product=product)

        # Fast providers — run concurrently (LCBO API)
        if fast:
            fast_results = await asyncio.gather(
                *[_search_provider(p, product, settings) for p in fast],
                return_exceptions=True,
            )
            for provider, result in zip(fast, fast_results):
                if isinstance(result, Exception):
                    row.lcbo_url = provider.build_search_url(product)
                    continue
                _assign_price(row, provider, result)

        # Slow providers — run sequentially with human-paced delays
        for provider in slow:
            from whiskycompare.providers._scraping_utils import human_delay

            result = await _search_provider(provider, product, settings)
            _assign_price(row, provider, result)

            # Always set the search URL (shown when price lookup fails)
            _set_search_url(row, provider, product)

            # Human-paced delay between searches
            await human_delay()

        rows.append(row)

    return ComparisonResult(rows=rows)


def _assign_price(row: ComparisonRow, provider: BaseProvider, result: SearchResult) -> None:
    """Assign the best price from a provider result to the comparison row."""
    if not result.prices:
        return
    # Take the first price (matcher will refine this in later phases)
    match provider.provider:
        case Provider.LCBO:
            row.lcbo_price = result.prices[0]
        case Provider.JD:
            row.jd_best = result.prices[0]
        case Provider.TAOBAO:
            row.taobao_best = result.prices[0]
        case Provider.WHISKY_EXCHANGE:
            row.whisky_exchange = result.prices[0]
        case Provider.MASTER_OF_MALT:
            row.master_of_malt = result.prices[0]


def _set_search_url(row: ComparisonRow, provider: BaseProvider, product: WhiskyProduct) -> None:
    """Set the search URL for a provider (shown when price lookup fails)."""
    url = provider.build_search_url(product)
    match provider.provider:
        case Provider.LCBO:
            row.lcbo_url = url
        case Provider.JD:
            row.jd_url = url
        case Provider.TAOBAO:
            row.taobao_url = url
        case Provider.WHISKY_EXCHANGE:
            row.tw_url = url
        case Provider.MASTER_OF_MALT:
            row.mom_url = url
        case _:
            pass
