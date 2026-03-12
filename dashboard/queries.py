"""
dashboard/queries.py — SQL helpers and DB connection management.

Provides:
  - get_db()                   per-request SQLite connection via flask.g
  - close_db()                 teardown handler
  - epoch_range_from_params()  parse range/from/to query params to epoch pair
  - format_duration()          human-readable duration string
  - get_timeline_page()        paginated outage list query
  - get_outage_detail()        single outage with latest snapshot data
  - get_freshness()            last successful scrape epoch
"""
import sqlite3
import time
from datetime import datetime, timedelta, timezone

from flask import current_app, g

from scraper.storage import init_db


def get_db() -> sqlite3.Connection:
    """Return (or open) the per-request SQLite connection stored in flask.g."""
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        conn = sqlite3.connect(db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        g.db = conn
    return g.db


def close_db(e=None) -> None:
    """Close the per-request DB connection if it was opened."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------------------
# Epoch range helpers
# ---------------------------------------------------------------------------

_PRESET_DAYS = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "1y": 365,
}

_PRESET_HOURS = {
    "1h": 1,
    "6h": 6,
    "12h": 12,
    "1d": 24,
    "3d": 72,
}


def epoch_range_from_params(args) -> tuple[int, int]:
    """Parse query params into (from_epoch, to_epoch) UTC epoch seconds.

    Accepted forms:
      - range=1h / 6h / 12h / 1d / 3d → last N hours from now
      - range=7d / 30d / 90d / 1y  → last N days from now
      - from=YYYY-MM-DD&to=YYYY-MM-DD → explicit date range (UTC midnight)
      - (no params)                 → defaults to 7d

    Raises:
      ValueError: if params are present but cannot be parsed, or range is
                  an unrecognised preset.
    """
    range_param = args.get("range")
    from_param = args.get("from")
    to_param = args.get("to")

    now = int(time.time())

    if range_param is not None:
        if range_param in _PRESET_DAYS:
            days = _PRESET_DAYS[range_param]
            return now - days * 86400, now
        if range_param in _PRESET_HOURS:
            hours = _PRESET_HOURS[range_param]
            return now - hours * 3600, now
        raise ValueError(f"Unknown range preset: {range_param!r}")

    if from_param is not None or to_param is not None:
        # Both must be present
        if from_param is None or to_param is None:
            raise ValueError("Both 'from' and 'to' params are required for custom date range")
        try:
            from_dt = datetime.strptime(from_param, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            to_dt = datetime.strptime(to_param, "%Y-%m-%d").replace(
                tzinfo=timezone.utc, hour=23, minute=59, second=59
            )
        except ValueError as exc:
            raise ValueError(f"Invalid date format (expected YYYY-MM-DD): {exc}") from exc
        return int(from_dt.timestamp()), int(to_dt.timestamp())

    # Default: 7d
    return now - 7 * 86400, now


# ---------------------------------------------------------------------------
# Duration formatting
# ---------------------------------------------------------------------------

def format_duration(first_seen_at: int, resolved_at: int | None) -> str:
    """Return a human-readable duration string.

    Args:
        first_seen_at: Epoch of the first snapshot that included this outage.
        resolved_at:   Epoch when resolved, or None if still ongoing.

    Returns:
        "Xh Ym" for resolved outages (or "Ym" if under 1 hour).
        "Ongoing (Xh Ym so far)" for ongoing outages.
    """
    end = resolved_at if resolved_at is not None else int(time.time())
    elapsed_seconds = max(0, end - first_seen_at)
    hours, rem = divmod(elapsed_seconds, 3600)
    minutes = rem // 60

    if resolved_at is not None:
        if hours > 0:
            return f"{hours}h {minutes}m"
        return f"{minutes}m"
    else:
        if hours > 0:
            return f"Ongoing ({hours}h {minutes}m so far)"
        return f"Ongoing ({minutes}m so far)"


# ---------------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------------

_TIMELINE_SQL = """
    SELECT
        o.fingerprint,
        o.start_time,
        o.cause,
        o.is_planned,
        o.lat,
        o.lng,
        o.resolved_at,
        s_first.scraped_at  AS first_seen_at,
        s_last.scraped_at   AS last_seen_at,
        os_latest.cust_affected,
        os_latest.crew_status,
        os_latest.etr,
        os_latest.etr_type,
        os_latest.etr_timestamp
    FROM outages o
    JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
    JOIN snapshots s_last  ON s_last.id  = o.last_seen_snapshot_id
    JOIN outage_snapshots os_latest
         ON  os_latest.fingerprint = o.fingerprint
         AND os_latest.snapshot_id = (
               SELECT MAX(snapshot_id)
               FROM outage_snapshots
               WHERE fingerprint = o.fingerprint
         )
    WHERE s_first.scraped_at BETWEEN ? AND ?
    ORDER BY s_first.scraped_at DESC
    LIMIT ? OFFSET ?
"""

_TIMELINE_COUNT_SQL = """
    SELECT COUNT(*) AS cnt
    FROM outages o
    JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
    WHERE s_first.scraped_at BETWEEN ? AND ?
"""


def get_timeline_page(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    page: int = 1,
    page_size: int = 25,
) -> dict:
    """Return a page of outage dicts ordered by first_seen DESC.

    Returns a dict with keys:
      outages   — list of outage dicts
      page      — current page number
      page_size — page size used
      has_next  — True if more pages exist
    """
    offset = (page - 1) * page_size
    rows = db.execute(_TIMELINE_SQL, (from_epoch, to_epoch, page_size + 1, offset)).fetchall()

    has_next = len(rows) > page_size
    rows = rows[:page_size]

    outages = []
    for row in rows:
        d = dict(row)
        d["duration"] = format_duration(d["first_seen_at"], d.get("resolved_at"))
        outages.append(d)

    return {
        "outages": outages,
        "page": page,
        "page_size": page_size,
        "has_next": has_next,
    }


_DETAIL_SQL = """
    SELECT
        o.fingerprint,
        o.start_time,
        o.cause,
        o.is_planned,
        o.lat,
        o.lng,
        o.lat_rounded,
        o.lng_rounded,
        o.resolved_at,
        s_first.scraped_at  AS first_seen_at,
        s_last.scraped_at   AS last_seen_at,
        os_latest.cust_affected,
        os_latest.crew_status,
        os_latest.etr,
        os_latest.etr_type,
        os_latest.etr_timestamp
    FROM outages o
    JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
    JOIN snapshots s_last  ON s_last.id  = o.last_seen_snapshot_id
    JOIN outage_snapshots os_latest
         ON  os_latest.fingerprint = o.fingerprint
         AND os_latest.snapshot_id = (
               SELECT MAX(snapshot_id)
               FROM outage_snapshots
               WHERE fingerprint = o.fingerprint
         )
    WHERE o.fingerprint = ?
"""


def get_outage_detail(db: sqlite3.Connection, fingerprint: str) -> dict | None:
    """Return a single outage dict with latest snapshot data, or None if not found."""
    row = db.execute(_DETAIL_SQL, (fingerprint,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["duration"] = format_duration(d["first_seen_at"], d.get("resolved_at"))
    return d


def get_freshness(db: sqlite3.Connection) -> dict:
    """Return last successful scrape timestamp.

    A successful poll is one where error_count = 0.

    Returns:
        {"last_success_at": epoch_int_or_None}
    """
    row = db.execute(
        "SELECT MAX(recorded_at) AS last_success_at FROM scraper_metrics WHERE error_count = 0"
    ).fetchone()
    last = row["last_success_at"] if row else None
    return {"last_success_at": last}
