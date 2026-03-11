"""
scraper/storage.py — SQLite DB init, snapshot creation, outage upsert, metrics

Provides the storage layer for the hydro-ottawa scraper.
All Kubra values are stored verbatim; normalization happens on read (SCRP-11).
"""
import sqlite3
import time
from pathlib import Path


def init_db(db_path: str) -> sqlite3.Connection:
    """Open (or create) the SQLite database, apply schema, and set PRAGMAs.

    Enables WAL journal mode, synchronous=NORMAL, and foreign key enforcement.
    Runs db/schema.sql via executescript to create tables and indexes if they
    do not already exist.

    Args:
        db_path: Filesystem path to the SQLite database file (use ':memory:'
                 is not supported here since WAL requires a file-based DB).

    Returns:
        An open sqlite3.Connection ready for use.
    """
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")

    schema_path = Path(__file__).parent.parent / "db" / "schema.sql"
    conn.executescript(schema_path.read_text())

    return conn


def create_snapshot(
    conn: sqlite3.Connection,
    generation_path: str,
    kubra_updated_at: int | None,
) -> int:
    """Insert a new snapshot row and return its row id.

    Args:
        conn: Active database connection.
        generation_path: The interval_generation_data path from currentState.
        kubra_updated_at: Kubra updatedAt epoch millis (may be None).

    Returns:
        The integer primary key of the newly inserted snapshot row.
    """
    cursor = conn.execute(
        "INSERT INTO snapshots (scraped_at, generation_path, kubra_updated_at) VALUES (?, ?, ?)",
        (int(time.time()), generation_path, kubra_updated_at),
    )
    conn.commit()
    return cursor.lastrowid


def upsert_outage(
    conn: sqlite3.Connection,
    fingerprint: str,
    first_seen_snapshot_id: int,
    start_time: str,
    cause: str | None,
    lat: float,
    lng: float,
) -> None:
    """Insert outage if fingerprint is new; silently skip if already exists (INSERT OR IGNORE).

    Sets is_planned=1 if cause starts with 'SO_'.
    Stores lat/lng verbatim and also rounded to 4 decimal places.

    Args:
        conn: Active database connection.
        fingerprint: SHA256-derived identity hash for this outage.
        first_seen_snapshot_id: Snapshot where this outage first appeared.
        start_time: Verbatim start_time string from Kubra.
        cause: Verbatim cause string from Kubra (may be None).
        lat: Raw latitude from Kubra.
        lng: Raw longitude from Kubra.
    """
    is_planned = 1 if (cause and cause.startswith("SO_")) else 0
    lat_rounded = round(lat, 4)
    lng_rounded = round(lng, 4)

    conn.execute(
        """INSERT OR IGNORE INTO outages
           (fingerprint, first_seen_snapshot_id, start_time, cause, is_planned,
            lat, lng, lat_rounded, lng_rounded)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (fingerprint, first_seen_snapshot_id, start_time, cause, is_planned,
         lat, lng, lat_rounded, lng_rounded),
    )
    conn.commit()


def insert_outage_snapshot(
    conn: sqlite3.Connection,
    snapshot_id: int,
    fingerprint: str,
    cust_affected: int | None,
    crew_status: str | None,
    etr: str | None,
    raw_json: str,
) -> None:
    """Store one outage-to-snapshot junction row with raw Kubra values verbatim.

    ETR is stored as-is regardless of format (ISO timestamp, "ETR-EXP", None,
    or any unknown string) per SCRP-11.

    Args:
        conn: Active database connection.
        snapshot_id: The snapshot this outage appeared in.
        fingerprint: The outage's identity fingerprint.
        cust_affected: Number of customers affected (may be None).
        crew_status: Verbatim crew status string from Kubra (may be None).
        etr: Verbatim ETR string from Kubra (ISO, "ETR-EXP", None, or unknown).
        raw_json: Full marker JSON blob from Kubra — stored verbatim.
    """
    conn.execute(
        """INSERT INTO outage_snapshots
           (snapshot_id, fingerprint, cust_affected, crew_status, etr, raw_json)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (snapshot_id, fingerprint, cust_affected, crew_status, etr, raw_json),
    )
    conn.commit()


def record_metrics(
    conn: sqlite3.Connection,
    poll_count: int,
    error_count: int,
    markers_fetched: int,
    duration_ms: int,
) -> None:
    """Insert one row into scraper_metrics for operational observability.

    Should be called on EVERY poll attempt — success or failure — so Phase 3
    freshness indicators can distinguish between quiet periods and scraper outages.

    Args:
        conn: Active database connection.
        poll_count: Number of polls represented by this row (typically 1).
        error_count: Number of errors in this cycle (0 for success, 1 for failure).
        markers_fetched: Total markers retrieved in this cycle.
        duration_ms: Wall-clock duration of the scrape cycle in milliseconds.
    """
    conn.execute(
        """INSERT INTO scraper_metrics
           (recorded_at, poll_count, error_count, markers_fetched, duration_ms)
           VALUES (?, ?, ?, ?, ?)""",
        (int(time.time()), poll_count, error_count, markers_fetched, duration_ms),
    )
    conn.commit()
