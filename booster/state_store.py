"""Optional zero-dependency SQLite persistence for Booster operational snapshots."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List


class SQLiteStateStore:
    """Persist Booster snapshots and invalidation records in WAL-mode SQLite."""

    def __init__(self, db_path: str | Path) -> None:
        """Initialize the SQLite state store with WAL journaling and busy timeout."""
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        """Open a configured SQLite connection with WAL mode and busy timeout."""
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _init_schema(self) -> None:
        """Create indexed operational tables if missing."""
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS booster_snapshots ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "recorded_at REAL NOT NULL, "
                "total_requests INTEGER NOT NULL, "
                "cache_hits INTEGER NOT NULL, "
                "cache_items INTEGER NOT NULL, "
                "cache_bytes INTEGER NOT NULL, "
                "plugins_json TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS booster_invalidations ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "recorded_at REAL NOT NULL, "
                "scope TEXT NOT NULL)"
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_time ON booster_snapshots(recorded_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_invalidations_time ON booster_invalidations(recorded_at)")

    def save_snapshot(self, snapshot: Dict[str, Any]) -> None:
        """Persist a redacted status snapshot without keys, paths, or payloads."""
        cache = snapshot.get("cache", {})
        metrics = snapshot.get("metrics", {})
        plugins = json.dumps(snapshot.get("plugins", {}), sort_keys=True)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO booster_snapshots "
                "(recorded_at, total_requests, cache_hits, cache_items, cache_bytes, plugins_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    time.time(),
                    int(metrics.get("total_requests", 0)),
                    int(metrics.get("cache_hits", 0)),
                    int(cache.get("items", 0)),
                    int(cache.get("bytes", 0)),
                    plugins,
                ),
            )

    def record_invalidation(self, scope: str) -> None:
        """Record one cache invalidation event scope."""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO booster_invalidations (recorded_at, scope) VALUES (?, ?)",
                (time.time(), scope),
            )

    def recent_invalidations(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Return recent invalidation scopes ordered newest-first."""
        bounded = max(1, min(int(limit), 200))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT recorded_at, scope FROM booster_invalidations ORDER BY id DESC LIMIT ?",
                (bounded,),
            ).fetchall()
        return [{"recorded_at": row[0], "scope": row[1]} for row in rows]

    def check_integrity(self) -> bool:
        """Verify database health using PRAGMA quick_check."""
        with self._connect() as conn:
            row = conn.execute("PRAGMA quick_check").fetchone()
        return bool(row and row[0] == "ok")
