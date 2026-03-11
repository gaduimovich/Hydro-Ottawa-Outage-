"""
scraper/state.py — scraper_state table read/write (SCRP-05)

Provides persistent key-value storage for stable Kubra identity values
(instanceId, viewId, deploymentId, last_generation_path, report UUIDs).
These values survive scraper restarts by being stored in SQLite.
"""
import sqlite3
import time


def get_state(conn: sqlite3.Connection, key: str) -> str | None:
    """Return stored value for key, or None if key does not exist."""
    row = conn.execute(
        "SELECT value FROM scraper_state WHERE key = ?", (key,)
    ).fetchone()
    return row[0] if row else None


def set_state(conn: sqlite3.Connection, key: str, value: str) -> None:
    """Persist key-value pair, overwriting any existing value for that key."""
    conn.execute(
        "INSERT OR REPLACE INTO scraper_state (key, value, fetched_at) VALUES (?, ?, ?)",
        (key, value, int(time.time())),
    )
    conn.commit()
