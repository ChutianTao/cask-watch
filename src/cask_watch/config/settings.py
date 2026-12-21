"""Application configuration loaded from environment variables and .env file."""

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CASK_WATCH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Cache
    cache_dir: Path = Path.home() / ".cache" / "cask-watch"
    cache_ttl_seconds: int = 21600  # 6 hours (gentle on api.lcbo.dev)

    # Network & concurrency
    proxy_url: Optional[str] = None
    provider_timeout: float = 20.0
    max_concurrency: int = 6
    lcbo_coveo_token: Optional[str] = None  # Auto-extracted from lcbo.com when unset

    # Currency exchange rates to CAD (CAD is base = 1.0)
    rate_cny_to_cad: float = 0.19  # 1 CNY ≈ 0.19 CAD
    rate_gbp_to_cad: float = 1.72  # 1 GBP ≈ 1.72 CAD
    rate_eur_to_cad: float = 1.47  # 1 EUR ≈ 1.47 CAD
    rate_usd_to_cad: float = 1.37  # 1 USD ≈ 1.37 CAD

    # Standard bottle volumes for normalization & break-even calculation
    standard_volume_ml: int = 750
    overseas_volume_ml: int = 700

    # Default HTML report output path
    default_report_path: Path = Path("cask_watch_report.html")
