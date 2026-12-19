"""Live CAD exchange rate service backed by the Bank of Canada Valet API."""

import httpx

from cask_watch.config.settings import Settings
from cask_watch.services.cache import PriceCache

BOC_VALET_URL = (
    "https://www.bankofcanada.ca/valet/observations/"
    "FXCNYCAD,FXGBPCAD,FXEURCAD,FXUSDCAD/json?recent=5"
)
_FX_CACHE_KEY = "boc_fx_rates_v1"
_FX_TTL_SECONDS = 43200  # 12 hours


async def refresh_exchange_rates(
    settings: Settings,
    cache: PriceCache | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, float]:
    """Fetch latest CAD exchange rates from Bank of Canada (cached 12h).

    Updates `settings` in place when live/cached rates are available and returns
    a dictionary of the active rates. Silently falls back to `settings` defaults
    if offline or unreachable.
    """
    if cache is not None:
        cached = cache.get_meta(_FX_CACHE_KEY, ttl_seconds=_FX_TTL_SECONDS)
        if cached:
            _apply_rates(settings, cached)
            return cached

    try:
        if client is not None:
            resp = await client.get(BOC_VALET_URL, timeout=6.0)
        else:
            async with httpx.AsyncClient(
                timeout=6.0, proxy=settings.proxy_url
            ) as temp_client:
                resp = await temp_client.get(BOC_VALET_URL)

        resp.raise_for_status()
        payload = resp.json()
        observations = payload.get("observations") or []
        if observations:
            # Sort by date descending to pick the most recent observation
            latest = max(observations, key=lambda obs: obs.get("d", ""))
            rates: dict[str, float] = {}
            mapping = {
                "FXCNYCAD": "cny",
                "FXGBPCAD": "gbp",
                "FXEURCAD": "eur",
                "FXUSDCAD": "usd",
            }
            for boc_key, short_key in mapping.items():
                val_str = (latest.get(boc_key) or {}).get("v")
                if val_str:
                    val = float(val_str)
                    if val > 0:
                        rates[short_key] = val

            if rates:
                rates["as_of"] = latest.get("d", "")  # type: ignore[assignment]
                _apply_rates(settings, rates)
                if cache is not None:
                    cache.set_meta(_FX_CACHE_KEY, rates)
                return rates
    except Exception:
        pass

    return {
        "cny": settings.rate_cny_to_cad,
        "gbp": settings.rate_gbp_to_cad,
        "eur": settings.rate_eur_to_cad,
        "usd": settings.rate_usd_to_cad,
    }


def _apply_rates(settings: Settings, rates: dict) -> None:
    if isinstance(rates.get("cny"), (int, float)) and rates["cny"] > 0:
        settings.rate_cny_to_cad = float(rates["cny"])
    if isinstance(rates.get("gbp"), (int, float)) and rates["gbp"] > 0:
        settings.rate_gbp_to_cad = float(rates["gbp"])
    if isinstance(rates.get("eur"), (int, float)) and rates["eur"] > 0:
        settings.rate_eur_to_cad = float(rates["eur"])
    if isinstance(rates.get("usd"), (int, float)) and rates["usd"] > 0:
        settings.rate_usd_to_cad = float(rates["usd"])
