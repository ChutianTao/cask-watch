"""Application configuration loaded from environment variables and .env file."""

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="WHISKYCOMPARE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Cache
    cache_dir: Path = Path.home() / ".cache" / "whiskycompare"
    cache_ttl_seconds: int = 3600  # 1 hour

    # Proxy (shared by all HTTP/scraping providers)
    proxy_url: Optional[str] = None

    # Per-provider timeouts (seconds)
    provider_timeout: int = 30

    # Currency exchange fallback rates (used when we can't fetch live rates).
    # CAD is the base (always 1.0).
    rate_cny_to_cad: float = 0.19  # 1 CNY ≈ 0.19 CAD
    rate_gbp_to_cad: float = 1.72  # 1 GBP ≈ 1.72 CAD
    rate_eur_to_cad: float = 1.47  # 1 EUR ≈ 1.47 CAD
    rate_usd_to_cad: float = 1.37  # 1 USD ≈ 1.37 CAD

    # Standard bottle size for normalization
    standard_volume_ml: int = 750
