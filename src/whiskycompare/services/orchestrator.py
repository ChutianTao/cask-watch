"""Orchestrator: runs LCBO queries and builds comparison rows with search links."""

from typing import Optional

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import ComparisonResult, ComparisonRow, PricePoint, Provider, WhiskyProduct
from whiskycompare.providers.base import BaseProvider, SearchResult
from whiskycompare.providers.registry import ProviderRegistry
from whiskycompare.services.cache import PriceCache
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
    """Run comparison: query LCBO, generate search links for all providers."""
    if settings is None:
        settings = Settings()

    if providers is None:
        selected = ProviderRegistry.all()
    else:
        selected = [p for p in ProviderRegistry.all() if p.provider in providers]

    if not selected:
        raise ValueError("No providers available")

    all_providers = ProviderRegistry.all()
    cache = PriceCache(settings) if use_cache else None

    rows: list[ComparisonRow] = []

    for product in products:
        row = ComparisonRow(product=product)

        # Generate search URLs for all registered providers
        for p in all_providers:
            _set_url(row, p, product)

        # Query selected providers (LCBO is the only one that returns prices)
        for provider in selected:
            cached = _cache_get(cache, product.sku, provider.provider)
            if cached is not None:
                normalize_price(cached, settings)
                _assign_direct(row, provider.provider, cached)
            else:
                result = await _search_provider(provider, product, settings)
                _assign(row, provider, result, product)
                _cache_put(cache, product.sku, provider.provider, result)

        rows.append(row)

    return ComparisonResult(rows=rows)


def _cache_get(cache: PriceCache | None, sku: str, provider: Provider) -> PricePoint | None:
    if cache is None:
        return None
    return cache.get(sku, provider)


def _cache_put(cache: PriceCache | None, sku: str, provider: Provider, result: SearchResult) -> None:
    if cache is None or not result.prices:
        return
    cache.set(sku, provider, result.prices[0])


def _assign_direct(row: ComparisonRow, provider: Provider, price: PricePoint) -> None:
    match provider:
        case Provider.LCBO:
            row.lcbo_price = price


def _assign(row: ComparisonRow, provider: BaseProvider, result: SearchResult, product: WhiskyProduct) -> None:
    if not result.prices:
        return
    # LCBO always returns exact match — take first
    if provider.provider == Provider.LCBO:
        _assign_direct(row, provider.provider, result.prices[0])


def _set_url(row: ComparisonRow, provider: BaseProvider, product: WhiskyProduct) -> None:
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
