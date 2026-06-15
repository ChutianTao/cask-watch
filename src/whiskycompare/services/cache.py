"""SQLite cache for provider price results.

Cache key: (sku, provider) — one cache entry per product per provider.
TTL is configurable; default 1 hour. Entries older than TTL are skipped.
"""

import json
import sqlite3
import time
from pathlib import Path
from typing import Optional

from whiskycompare.config.settings import Settings
from whiskycompare.models.whiskey import PricePoint, Provider


class PriceCache:
    """SQLite-backed cache for PricePoint results."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or Settings()
        self._db_path = self._settings.cache_dir / "prices.db"
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._db_path))
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                sku TEXT NOT NULL,
                provider TEXT NOT NULL,
                data TEXT NOT NULL,
                cached_at REAL NOT NULL,
                PRIMARY KEY (sku, provider)
            )
        """)
        self._conn.commit()

    def get(self, sku: str, provider: Provider) -> Optional[PricePoint]:
        """Get a cached price, or None if expired/missing."""
        row = self._conn.execute(
            "SELECT data, cached_at FROM prices WHERE sku = ? AND provider = ?",
            (sku, provider.value),
        ).fetchone()
        if row is None:
            return None

        data_json, cached_at = row
        age = time.time() - cached_at
        if age > self._settings.cache_ttl_seconds:
            return None

        try:
            return PricePoint.model_validate_json(data_json)
        except Exception:
            return None

    def set(self, sku: str, provider: Provider, price: PricePoint) -> None:
        """Store a price in the cache."""
        self._conn.execute(
            "INSERT OR REPLACE INTO prices (sku, provider, data, cached_at) VALUES (?, ?, ?, ?)",
            (sku, provider.value, price.model_dump_json(), time.time()),
        )
        self._conn.commit()

    def stats(self) -> dict:
        """Return cache statistics."""
        total = self._conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
        # Count expired entries
        expired = self._conn.execute(
            "SELECT COUNT(*) FROM prices WHERE ? - cached_at > ?",
            (time.time(), self._settings.cache_ttl_seconds),
        ).fetchone()[0]
        return {"total": total, "expired": expired, "fresh": total - expired}

    def clear(self) -> None:
        """Remove all cached entries."""
        self._conn.execute("DELETE FROM prices")
        self._conn.commit()
