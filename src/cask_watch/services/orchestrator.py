"""Orchestrator: runs concurrent price queries, normalizes prices, and attaches search links."""

import asyncio
from contextlib import nullcontext

import httpx

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import (
    ComparisonResult,
    ComparisonRow,
    PricePoint,
    Provider,
    WhiskyProduct,
)
from cask_watch.providers.base import BaseProvider, SearchResult
from cask_watch.providers.lcbo import LcboProvider, build_lcbo_thumbnail_url
from cask_watch.providers.registry import build_default_providers
from cask_watch.services.cache import PriceCache
from cask_watch.services.fx import refresh_exchange_rates
from cask_watch.services.normalizer import normalize_price


async def run_comparison(
    products: list[WhiskyProduct],
    providers: list[Provider] | None = None,
    provider_instances: list[BaseProvider] | None = None,
    settings: Settings | None = None,
    use_cache: bool = True,
    refresh_fx: bool = True,
    preloaded_lcbo_prices: dict[str, PricePoint] | None = None,
) -> ComparisonResult:
    """Run comparison concurrently across selected providers for all products."""
    cfg = settings.model_copy() if settings is not None else Settings()
    all_providers = (
        provider_instances
        if provider_instances is not None
        else build_default_providers(cfg)
    )

    if providers is None:
        selected = all_providers
    else:
        allowed = set(providers)
        selected = [p for p in all_providers if p.provider in allowed]

    if not selected:
        raise ValueError("No providers selected for comparison")

    live_selected = [p for p in selected if p.is_live_price_provider]

    sem_general = asyncio.Semaphore(max(1, cfg.max_concurrency))
    sem_lcbo = asyncio.Semaphore(1)  # api.lcbo.dev errors on concurrent GraphQL resolvers
    sem_cn = asyncio.Semaphore(min(4, max(1, cfg.max_concurrency)))

    cache_ctx = PriceCache(cfg) if use_cache else nullcontext(None)

    with cache_ctx as cache:
        async with httpx.AsyncClient(
            timeout=cfg.provider_timeout,
            proxy=cfg.proxy_url,
            follow_redirects=True,
        ) as client:
            if refresh_fx:
                await refresh_exchange_rates(cfg, cache=cache, client=client)

            rows = [ComparisonRow(product=product) for product in products]

            # Populate search URLs for all registered/selected providers
            url_providers = all_providers if providers is None else selected
            for row in rows:
                for p in url_providers:
                    row.search_urls[p.provider] = p.build_search_url(row.product)

            # Pre-batch uncached LCBO SKUs in a single Coveo search request when supported
            batch_lcbo: dict[str, PricePoint] = dict(preloaded_lcbo_prices or {})
            batch_queried_lcbo_skus: set[str] = set()
            lcbo_provider = next(
                (p for p in live_selected if p.provider == Provider.LCBO),
                None,
            )
            if lcbo_provider is not None and callable(
                getattr(lcbo_provider, "batch_search_coveo", None)
            ):
                uncached_lcbo_products: list[WhiskyProduct] = []
                seen_skus: set[str] = set()
                for row in rows:
                    sku = row.product.sku
                    if sku in batch_lcbo or sku in seen_skus:
                        continue
                    if cache is not None and cache.get(sku, Provider.LCBO) is not None:
                        continue
                    seen_skus.add(sku)
                    uncached_lcbo_products.append(row.product)
                if len(uncached_lcbo_products) >= 2:
                    batch_queried_lcbo_skus = {p.sku for p in uncached_lcbo_products}
                    fetched = await lcbo_provider.batch_search_coveo(
                        uncached_lcbo_products, client
                    )
                    if fetched:
                        batch_lcbo.update(fetched)

            # Build concurrent tasks for live price providers
            tasks = []
            for row in rows:
                for provider in live_selected:
                    if (
                        provider.provider == Provider.LCBO
                        and row.product.sku in batch_lcbo
                    ):
                        pre = normalize_price(batch_lcbo[row.product.sku], cfg)
                        row.prices[Provider.LCBO] = pre
                        if cache is not None:
                            cache.set(row.product.sku, Provider.LCBO, pre)
                        continue
                    if provider.provider == Provider.LCBO:
                        sem = sem_lcbo
                    elif provider.provider == Provider.CN_MARKET:
                        sem = sem_cn
                    else:
                        sem = sem_general
                    tasks.append(
                        _populate_price(
                            row=row,
                            provider=provider,
                            settings=cfg,
                            cache=cache,
                            client=client,
                            sem=sem,
                            skip_coveo=(
                                provider.provider == Provider.LCBO
                                and row.product.sku in batch_queried_lcbo_skus
                            ),
                        )
                    )

            if tasks:
                await asyncio.gather(*tasks)

    return ComparisonResult(
        rows=rows,
        rate_cny_to_cad=cfg.rate_cny_to_cad,
        rate_gbp_to_cad=cfg.rate_gbp_to_cad,
        rate_eur_to_cad=cfg.rate_eur_to_cad,
    )


async def _populate_price(
    row: ComparisonRow,
    provider: BaseProvider,
    settings: Settings,
    cache: PriceCache | None,
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    *,
    skip_coveo: bool = False,
) -> None:
    """Resolve price from cache or network for a single (product, provider) pair."""
    sku = row.product.sku
    prov_enum = provider.provider

    if cache is not None:
        cached = cache.get(sku, prov_enum)
        if cached is not None:
            if prov_enum == Provider.LCBO and not cached.thumbnail_url:
                cached.thumbnail_url = build_lcbo_thumbnail_url(sku)
            normalize_price(cached, settings)
            row.prices[prov_enum] = cached
            return

    async with sem:
        result = await _safe_search(
            provider, row.product, client, skip_coveo=skip_coveo
        )

    if result.prices:
        best = normalize_price(result.prices[0], settings)
        row.prices[prov_enum] = best
        if cache is not None:
            cache.set(sku, prov_enum, best)
    elif result.errors:
        # Stale-while-error fallback: keep last known price if upstream rate-limits
        stale = cache.get(sku, prov_enum, allow_stale=True) if cache is not None else None
        if stale is not None:
            if prov_enum == Provider.LCBO and not stale.thumbnail_url:
                stale.thumbnail_url = build_lcbo_thumbnail_url(sku)
            stale.source_note = (
                "LCBO 缓存价 (API限流回退)"
                if prov_enum == Provider.LCBO
                else "缓存行情 (网络异常回退)"
            )
            normalize_price(stale, settings)
            row.prices[prov_enum] = stale
        else:
            row.errors[prov_enum] = "; ".join(result.errors)


async def _safe_search(
    provider: BaseProvider,
    product: WhiskyProduct,
    client: httpx.AsyncClient,
    *,
    skip_coveo: bool = False,
) -> SearchResult:
    try:
        if skip_coveo and isinstance(provider, LcboProvider):
            return await provider.search(product, client=client, skip_coveo=True)
        return await provider.search(product, client=client)
    except Exception as e:
        return SearchResult(prices=[], errors=[str(e)])
