"""Unit tests for SQLite PriceCache and concurrent Orchestrator with stale-while-error."""

from decimal import Decimal
import json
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
from cask_watch.providers.lcbo import (
    LCBO_COVEO_URL,
    LCBO_GRAPHQL_URL,
    LCBO_STOREFRONT_URL,
    LcboProvider,
)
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


@pytest.mark.asyncio
async def test_orchestrator_batch_coveo_and_graphql_fallback(tmp_path, monkeypatch):
    """Batch Coveo fetches multiple LCBO SKUs in 1 POST and falls back to GraphQL only for misses."""
    settings = Settings(
        cache_dir=tmp_path,
        lcbo_coveo_token="xx11111111-1111-1111-1111-111111111111",
        rate_eur_to_cad=1.51,
    )
    products = [
        _product("12385"),
        _product("248518"),
        _product("99999"),
    ]

    coveo_payloads: list[dict] = []
    graphql_skus: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        body = json.loads(request.content.decode("utf-8"))
        if url == LCBO_COVEO_URL:
            coveo_payloads.append(body)
            assert request.headers.get("Authorization") == (
                "Bearer xx11111111-1111-1111-1111-111111111111"
            )
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "title": "Glenfiddich 12 Year Old",
                            "clickUri": "https://www.lcbo.com/en/glenfiddich-12-12385",
                            "raw": {
                                "permanentid": "12385",
                                "ec_price": 79.95,
                                "ec_promo_price": 74.95,
                                "ec_final_price": 74.95,
                                "lcbo_current_offer": ["On Sale"],
                                "lcbo_unit_volume_int": 750,
                                "is_buyable": True,
                            },
                        },
                        {
                            "title": "Talisker 10 Year Old",
                            "clickUri": "https://www.lcbo.com/en/talisker-10-248518",
                            "raw": {
                                "permanentid": "248518",
                                "ec_price": 109.95,
                                "ec_final_price": 109.95,
                                "lcbo_unit_volume_int": 750,
                                "is_buyable": True,
                            },
                        },
                    ]
                },
            )
        if url == LCBO_GRAPHQL_URL:
            sku = body["variables"]["sku"]
            graphql_skus.append(sku)
            return httpx.Response(
                200,
                json={
                    "data": {
                        "products": {
                            "edges": [
                                {
                                    "node": {
                                        "sku": sku,
                                        "name": "Fallback Bottle",
                                        "priceInCents": 8995,
                                        "unitVolumeMl": 750,
                                        "isBuyable": True,
                                    }
                                }
                            ]
                        }
                    }
                },
            )
        raise AssertionError(f"Unexpected request URL: {url}")

    real_async_client = httpx.AsyncClient

    def _mock_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(
        "cask_watch.services.orchestrator.httpx.AsyncClient", _mock_client
    )

    lcbo = LcboProvider(settings)
    res = await run_comparison(
        products=products,
        provider_instances=[lcbo],
        settings=settings,
        use_cache=True,
        refresh_fx=False,
    )

    # Single Coveo batch POST for all 3 SKUs; GraphQL fallback only for missing SKU 99999
    assert len(coveo_payloads) == 1
    assert coveo_payloads[0]["numberOfResults"] == 3
    for sku in ("12385", "248518", "99999"):
        assert f'"{sku}"' in coveo_payloads[0]["aq"]
    assert graphql_skus == ["99999"]

    by_sku = {r.product.sku: r for r in res.rows}
    assert by_sku["12385"].prices[Provider.LCBO].price_local == Decimal("74.95")
    assert by_sku["12385"].prices[Provider.LCBO].is_on_sale is True
    assert by_sku["248518"].prices[Provider.LCBO].price_local == Decimal("109.95")
    assert by_sku["99999"].prices[Provider.LCBO].price_local == Decimal("89.95")
    assert res.rate_eur_to_cad == 1.51

    # Second run hits cache without any additional network requests
    res2 = await run_comparison(
        products=products,
        provider_instances=[lcbo],
        settings=settings,
        use_cache=True,
        refresh_fx=False,
    )
    assert len(coveo_payloads) == 1
    assert graphql_skus == ["99999"]
    assert len(res2.rows) == 3


@pytest.mark.asyncio
async def test_batch_search_coveo_refreshes_401_and_handles_partial_errors(
    tmp_path, monkeypatch
):
    """batch_search_coveo refreshes expired token on 401 and returns partial hits on chunk error."""
    monkeypatch.setattr("cask_watch.providers.lcbo._cached_coveo_token", "xx00000000-0000-0000-0000-000000000000")
    settings = Settings(cache_dir=tmp_path)
    fresh_token = "xx22222222-2222-2222-2222-222222222222"
    products = [_product("12385"), _product("248518"), _product("33333")]
    coveo_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal coveo_calls
        url = str(request.url)
        if url == LCBO_STOREFRONT_URL:
            return httpx.Response(200, text=f'var token = "{fresh_token}";')
        if url == LCBO_COVEO_URL:
            coveo_calls += 1
            if coveo_calls == 1:
                return httpx.Response(401, json={"message": "Unauthorized"})
            if coveo_calls == 2:
                assert request.headers.get("Authorization") == f"Bearer {fresh_token}"
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "title": "Glenfiddich 12",
                                "raw": {
                                    "permanentid": "12385",
                                    "ec_price": 79.95,
                                    "lcbo_unit_volume_int": 750,
                                },
                            }
                        ]
                    },
                )
            # Second chunk simulates upstream failure — must not raise
            return httpx.Response(503, text="Service Unavailable")
        raise AssertionError(f"Unexpected URL: {url}")

    lcbo = LcboProvider(settings)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        got = await lcbo.batch_search_coveo(products, http, chunk_size=2)

    assert coveo_calls == 3
    assert set(got.keys()) == {"12385"}
    assert got["12385"].price_local == Decimal("79.95")
