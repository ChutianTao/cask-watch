"""Unit tests for SQLite PriceCache and concurrent Orchestrator with stale-while-error."""

from decimal import Decimal
import time

import httpx
import pytest

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import (
    Currency,
    PricePoint,
    Provider,
    WhiskyCategory,
    WhiskyProduct,
)
from cask_watch.providers.base import BaseProvider, SearchResult
from cask_watch.services.cache import PriceCache
from cask_watch.services.orchestrator import run_comparison


class _FakeProvider(BaseProvider):
    def __init__(
        self,
        provider_enum: Provider,
        currency: Currency,
        price_local: Decimal | None = None,
        volume_ml: int = 750,
        error: str | None = None,
    ):
        self._provider = provider_enum
        self._currency = currency
        self._price_local = price_local
        self._volume_ml = volume_ml
        self._error = error
        self.calls = 0

    @property
    def provider(self) -> Provider:
        return self._provider

    @property
    def display_name(self) -> str:
        return self._provider.value

    @property
    def currency(self) -> Currency:
        return self._currency

    def build_search_url(self, product: WhiskyProduct) -> str:
        return f"https://example.test/{self._provider.value}/{product.sku}"

    async def search(
        self,
        product: WhiskyProduct,
        client: httpx.AsyncClient | None = None,
    ) -> SearchResult:
        self.calls += 1
        if self._error:
            return SearchResult(prices=[], errors=[self._error])
        assert self._price_local is not None
        return SearchResult(
            prices=[
                PricePoint(
                    provider=self._provider,
                    product_name=product.name,
                    product_url=self.build_search_url(product),
                    price_local=self._price_local,
                    currency=self._currency,
                    volume_ml=self._volume_ml,
                )
            ],
            errors=[],
        )


def _product(sku: str = "12385") -> WhiskyProduct:
    return WhiskyProduct(
        sku=sku,
        brand="Glenfiddich",
        name="12 Year Old Single Malt Scotch Whisky",
        name_cn="格兰菲迪12年",
        category=WhiskyCategory.SINGLE_MALT,
        age_years=12,
    )


def test_price_cache_roundtrip_expiry_and_stale(tmp_path):
    settings = Settings(cache_dir=tmp_path, cache_ttl_seconds=60)
    price = PricePoint(
        provider=Provider.LCBO,
        product_name="Glenfiddich 12",
        product_url="https://lcbo.com",
        price_local=Decimal("79.95"),
        currency=Currency.CAD,
        volume_ml=750,
    )

    with PriceCache(settings) as cache:
        cache.set("12385", Provider.LCBO, price)
        assert cache.get("12385", Provider.LCBO) is not None
        assert cache.stats()["fresh"] == 1

        # Force entry timestamp into the past
        cache._conn.execute(
            "UPDATE prices SET cached_at = ? WHERE sku = ?",
            (time.time() - 3600, "12385"),
        )
        cache._conn.commit()

        assert cache.get("12385", Provider.LCBO) is None
        assert cache.get("12385", Provider.LCBO, allow_stale=True) is not None
        assert cache.stats()["expired"] == 1

        cache.set_meta("fx", {"cny": 0.21})
        assert cache.get_meta("fx") == {"cny": 0.21}

        cache.clear()
        assert cache.stats()["total"] == 0


@pytest.mark.asyncio
async def test_orchestrator_runs_all_providers_and_caches(tmp_path):
    settings = Settings(cache_dir=tmp_path, rate_cny_to_cad=0.20)
    p_lcbo = _FakeProvider(Provider.LCBO, Currency.CAD, Decimal("80.00"), 750)
    p_cn = _FakeProvider(Provider.CN_MARKET, Currency.CNY, Decimal("210"), 700)

    res1 = await run_comparison(
        products=[_product()],
        provider_instances=[p_lcbo, p_cn],
        settings=settings,
        use_cache=True,
        refresh_fx=False,
    )
    assert p_lcbo.calls == 1
    assert p_cn.calls == 1
    row = res1.rows[0]
    assert row.prices[Provider.LCBO].price_cad_per_750ml == Decimal("80.00")
    assert row.prices[Provider.CN_MARKET].price_cad_per_750ml == Decimal("45.00")
    assert row.cheapest is row.prices[Provider.CN_MARKET]

    # Second run should hit cache without calling network providers again
    res2 = await run_comparison(
        products=[_product()],
        provider_instances=[p_lcbo, p_cn],
        settings=settings,
        use_cache=True,
        refresh_fx=False,
    )
    assert p_lcbo.calls == 1
    assert p_cn.calls == 1
    assert res2.rows[0].prices[Provider.LCBO].price_local == Decimal("80.00")


@pytest.mark.asyncio
async def test_orchestrator_stale_while_error_fallback(tmp_path):
    settings = Settings(cache_dir=tmp_path, cache_ttl_seconds=60)
    stale_price = PricePoint(
        provider=Provider.LCBO,
        product_name="Glenfiddich 12",
        product_url="https://lcbo.com",
        price_local=Decimal("79.95"),
        currency=Currency.CAD,
        volume_ml=750,
    )
    with PriceCache(settings) as cache:
        cache.set("12385", Provider.LCBO, stale_price)
        cache._conn.execute(
            "UPDATE prices SET cached_at = ? WHERE sku = ?",
            (time.time() - 7200, "12385"),
        )
        cache._conn.commit()

    failing_lcbo = _FakeProvider(Provider.LCBO, Currency.CAD, error="HTTP 500")
    res = await run_comparison(
        products=[_product()],
        provider_instances=[failing_lcbo],
        settings=settings,
        use_cache=True,
        refresh_fx=False,
    )
    row = res.rows[0]
    assert Provider.LCBO in row.prices
    assert row.prices[Provider.LCBO].price_local == Decimal("79.95")
    assert "缓存价" in (row.prices[Provider.LCBO].source_note or "")
    assert not row.errors
