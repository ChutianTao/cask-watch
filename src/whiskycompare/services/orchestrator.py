"""Orchestrator: runs all providers against all SKUs and builds comparison rows."""

import asyncio
from typing import Optional

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import ComparisonResult, ComparisonRow, PricePoint, Provider, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult
from whiskycompare.providers.registry import ProviderRegistry
from whiskycompare.services.cache import PriceCache
from whiskycompare.services.matcher import best_match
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
    use_cache: bool = True,
) -> ComparisonResult:
    """Run a full comparison: for each product, query all selected providers.

    LCBO runs concurrently (fast API), overseas providers run sequentially
    with human-paced delays to avoid triggering rate limits / blocks.

    When use_cache is True, cached results (within TTL) are reused and
    fresh results are stored back to the cache.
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

    cache = PriceCache(settings) if use_cache else None

    fast = [p for p in provider_instances if p.provider == Provider.LCBO]
    slow = [p for p in provider_instances if p.provider != Provider.LCBO]

    rows: list[ComparisonRow] = []

    # Always generate search links for all registered providers
    all_providers = ProviderRegistry.all()

    for product in products:
        row = ComparisonRow(product=product)

        # Set search URLs for all providers (even those not queried)
        for p in all_providers:
            _set_search_url(row, p, product)

        # ---- Fast providers (LCBO, concurrent) ----
        for provider in fast:
            cached = _cache_get(cache, product.sku, provider.provider)
            if cached is not None:
                normalize_price(cached, settings)
                _assign_price_direct(row, provider.provider, cached)
            else:
                # Only LCBO runs here currently, so it's a single gather
                result = await _search_provider(provider, product, settings)
                _assign_price(row, provider, result, product)
                _cache_put(cache, product.sku, provider.provider, result)

        # ---- Slow providers (sequential, human-paced) ----
        for provider in slow:
            from whiskycompare.providers._scraping_utils import human_delay

            cached = _cache_get(cache, product.sku, provider.provider)
            if cached is not None:
                normalize_price(cached, settings)
                _assign_price_direct(row, provider.provider, cached)
            else:
                result = await _search_provider(provider, product, settings)
                _assign_price(row, provider, result, product)
                _cache_put(cache, product.sku, provider.provider, result)
                # Delay only on actual network calls
                await human_delay()

        rows.append(row)

    from whiskycompare.providers._scraping_utils import close_browser
    await close_browser()

    return ComparisonResult(rows=rows)


def _cache_get(cache: PriceCache | None, sku: str, provider: Provider) -> PricePoint | None:
    """Get a cached price point, or None."""
    if cache is None:
        return None
    return cache.get(sku, provider)


def _cache_put(cache: PriceCache | None, sku: str, provider: Provider, result: SearchResult) -> None:
    """Store the first price from a search result in cache (if any)."""
    if cache is None or not result.prices:
        return
    cache.set(sku, provider, result.prices[0])


def _assign_price_direct(row: ComparisonRow, provider: Provider, price: PricePoint) -> None:
    """Assign a price directly to a row (no matching needed — from cache or exact lookup)."""
    match provider:
        case Provider.LCBO:
            row.lcbo_price = price
        case Provider.JD:
            row.jd_best = price
        case Provider.TAOBAO:
            row.taobao_best = price
        case Provider.WHISKY_EXCHANGE:
            row.whisky_exchange = price
        case Provider.MASTER_OF_MALT:
            row.master_of_malt = price


def _assign_price(
    row: ComparisonRow,
    provider: BaseProvider,
    result: SearchResult,
    product: WhiskyProduct,
) -> None:
    """Assign the best-matching price from a provider result to the comparison row."""
    if not result.prices:
        return

    if provider.provider == Provider.LCBO:
        price = result.prices[0]
    else:
        price = best_match(product, result.prices)

    if price is None:
        return

    _assign_price_direct(row, provider.provider, price)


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
