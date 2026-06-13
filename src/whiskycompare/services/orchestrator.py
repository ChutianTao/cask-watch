"""Orchestrator: runs all providers against all SKUs and builds comparison rows."""

import asyncio
from typing import Optional

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import ComparisonResult, ComparisonRow, Provider, WhiskyProduct
from whiskycompare.providers.base import BaseProvider
from whiskycompare.providers.registry import ProviderRegistry
from whiskycompare.services.normalizer import normalize_price


async def _search_provider(
    provider: BaseProvider,
    product: WhiskyProduct,
    settings: Settings,
) -> Optional[ComparisonRow]:
    """Search one provider for one product. Returns None if lookup fails."""
    result = await provider.search(product)
    if not result.prices:
        return None
    # Normalize all prices
    for p in result.prices:
        normalize_price(p, settings)
    # For now, just take the first result (best match handled by matcher in later phases)
    return result.prices[0]


async def run_comparison(
    products: list[WhiskyProduct],
    providers: list[Provider] | None = None,
    settings: Settings | None = None,
) -> ComparisonResult:
    """Run a full comparison: for each product, query all selected providers concurrently.

    Args:
        products: List of WhiskyProduct SKUs to compare.
        providers: Which providers to use. If None, use all registered.
        settings: Application settings. Creates default if None.

    Returns:
        ComparisonResult with one row per product.
    """
    if settings is None:
        settings = Settings()

    # Select providers
    if providers is None:
        provider_instances = ProviderRegistry.all()
    else:
        provider_instances = [
            p for p in ProviderRegistry.all() if p.provider in providers
        ]

    if not provider_instances:
        raise ValueError("No providers available")

    rows: list[ComparisonRow] = []

    for product in products:
        # Query all providers concurrently for this product
        tasks = [
            _search_provider(p, product, settings) for p in provider_instances
        ]
        prices = await asyncio.gather(*tasks, return_exceptions=True)

        row = ComparisonRow(product=product)

        for provider, price in zip(provider_instances, prices):
            if isinstance(price, Exception):
                continue  # Skip failed providers for now; log in later phase
            if price is None:
                continue
            match provider.provider:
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

        rows.append(row)

    return ComparisonResult(rows=rows)
