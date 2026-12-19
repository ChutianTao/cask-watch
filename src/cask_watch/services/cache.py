"""SQLite cache for provider price results and exchange rates.

Cache key: (sku, provider) — one cache entry per product per provider.
TTL is configurable; default 1 hour. Entries older than TTL are skipped.
"""

import json
import sqlite3
import time
from typing import Optional

from cask_watch.config.settings import Settings
from cask_watch.models.whiskey import PricePoint, Provider


class PriceCache:
    """SQLite-backed cache for PricePoint results and FX metadata."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or Settings()
        self._db_path = self._settings.cache_dir / "prices.db"
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._db_path))
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prices (
                sku TEXT NOT NULL,
                provider TEXT NOT NULL,
                data TEXT NOT NULL,
                cached_at REAL NOT NULL,
                PRIMARY KEY (sku, provider)
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                data TEXT NOT NULL,
                cached_at REAL NOT NULL
            )
            """
        )
        self._conn.commit()

    def __enter__(self) -> "PriceCache":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        if getattr(self, "_conn", None) is not None:
            self._conn.close()

    @property
    def db_path(self):
        return self._db_path

    def get(
        self,
        sku: str,
        provider: Provider,
        *,
        allow_stale: bool = False,
    ) -> Optional[PricePoint]:
        """Get a cached price, or None if missing (or expired unless allow_stale=True)."""
        row = self._conn.execute(
            "SELECT data, cached_at FROM prices WHERE sku = ? AND provider = ?",
            (sku, provider.value),
        ).fetchone()
        if row is None:
            return None

        data_json, cached_at = row
        if not allow_stale and (time.time() - cached_at > self._settings.cache_ttl_seconds):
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

    def get_meta(self, key: str, ttl_seconds: int = 43200) -> Optional[dict]:
        """Retrieve cached JSON metadata (e.g. live exchange rates)."""
        row = self._conn.execute(
            "SELECT data, cached_at FROM metadata WHERE key = ?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        data_json, cached_at = row
        if time.time() - cached_at > ttl_seconds:
            return None
        try:
            return json.loads(data_json)
        except Exception:
            return None

    def set_meta(self, key: str, value: dict) -> None:
        """Store JSON metadata in the cache."""
        self._conn.execute(
            "INSERT OR REPLACE INTO metadata (key, data, cached_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), time.time()),
        )
        self._conn.commit()

    def stats(self) -> dict:
        """Return cache statistics."""
        total = self._conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
        expired = self._conn.execute(
            "SELECT COUNT(*) FROM prices WHERE ? - cached_at > ?",
            (time.time(), self._settings.cache_ttl_seconds),
        ).fetchone()[0]
        return {"total": total, "expired": expired, "fresh": total - expired}

    def clear(self) -> None:
        """Remove all cached entries."""
        self._conn.execute("DELETE FROM prices")
        self._conn.execute("DELETE FROM metadata")
        self._conn.commit()
