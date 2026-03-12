"""
scraper/storage.py — SQLite DB init, snapshot creation, outage upsert, metrics

Provides the storage layer for the hydro-ottawa scraper.
All Kubra values are stored verbatim; normalization happens on read (SCRP-11).
"""
import sqlite3
import time
from pathlib import Path

from scraper.etr_parser import parse_etr


def init_db(db_path: str) -> sqlite3.Connection:
    """Open (or create) the SQLite database, apply schema, and set PRAGMAs.

    Enables WAL journal mode, synchronous=NORMAL, and foreign key enforcement.
    Runs db/schema.sql via executescript to create tables and indexes if they
    do not already exist.  Then applies 002_lifecycle migration idempotently.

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

    migrate_db(conn)

    return conn


def migrate_db(conn: sqlite3.Connection) -> None:
    """Apply db/migrations/002_lifecycle.sql idempotently.

    Each ALTER TABLE statement is executed individually; a sqlite3.OperationalError
    for "duplicate column name" is silently swallowed so the function is safe to
    call on a database that has already been migrated.

    Args:
        conn: Active database connection.
    """
    migration_path = Path(__file__).parent.parent / "db" / "migrations" / "002_lifecycle.sql"
    sql = migration_path.read_text()

    for statement in sql.split(";"):
        # Strip comment lines within the block, then check if anything remains
        lines = [ln for ln in statement.splitlines() if not ln.strip().startswith("--")]
        stripped = "\n".join(lines).strip()
        if not stripped:
            continue
        try:
            conn.execute(stripped)
            conn.commit()
        except sqlite3.OperationalError as exc:
            if "duplicate column name" in str(exc).lower():
                pass  # already migrated — idempotent
            else:
                raise

    # Migration 003: analytics indexes — CREATE INDEX IF NOT EXISTS is fully idempotent
    migration_path_003 = Path(__file__).parent.parent / "db" / "migrations" / "003_analytics_indexes.sql"
    sql_003 = migration_path_003.read_text()

    for statement in sql_003.split(";"):
        lines = [ln for ln in statement.splitlines() if not ln.strip().startswith("--")]
        stripped = "\n".join(lines).strip()
        if not stripped:
            continue
        conn.execute(stripped)
        conn.commit()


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
    last_seen_snapshot_id: int | None = None,
) -> None:
    """Insert or update an outage row.

    On first sight: inserts with last_seen_snapshot_id = first_seen_snapshot_id.
    On subsequent polls: updates last_seen_snapshot_id and clears resolved_at
    (handles reopen).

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
        last_seen_snapshot_id: Current snapshot id (defaults to
            first_seen_snapshot_id if not provided).
    """
    is_planned = 1 if (cause and cause.startswith("SO_")) else 0
    lat_rounded = round(lat, 4)
    lng_rounded = round(lng, 4)

    if last_seen_snapshot_id is None:
        last_seen_snapshot_id = first_seen_snapshot_id

    conn.execute(
        """INSERT INTO outages
           (fingerprint, first_seen_snapshot_id, last_seen_snapshot_id,
            start_time, cause, is_planned, lat, lng, lat_rounded, lng_rounded)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(fingerprint) DO UPDATE SET
               last_seen_snapshot_id = excluded.last_seen_snapshot_id,
               resolved_at = NULL""",
        (fingerprint, first_seen_snapshot_id, last_seen_snapshot_id,
         start_time, cause, is_planned, lat, lng, lat_rounded, lng_rounded),
    )
    conn.commit()


def detect_resolutions(
    conn: sqlite3.Connection,
    snapshot_id: int,
    active_fingerprints: set,
) -> None:
    """Mark as resolved all open outages absent from the current snapshot.

    For each outage that is still open (resolved_at IS NULL) and whose fingerprint
    is not in active_fingerprints, sets resolved_at to the scraped_at timestamp of
    its last_seen snapshot.

    Args:
        conn: Active database connection.
        snapshot_id: The snapshot that was just processed (unused directly but
            kept for symmetry with callers).
        active_fingerprints: Set of fingerprints seen in the current poll.
    """
    if active_fingerprints:
        placeholders = ",".join("?" * len(active_fingerprints))
        conn.execute(
            f"""UPDATE outages
                SET resolved_at = (
                    SELECT scraped_at FROM snapshots
                    WHERE id = outages.last_seen_snapshot_id
                )
                WHERE resolved_at IS NULL
                AND fingerprint NOT IN ({placeholders})""",
            tuple(active_fingerprints),
        )
    else:
        # No active outages — resolve everything still open
        conn.execute(
            """UPDATE outages
               SET resolved_at = (
                   SELECT scraped_at FROM snapshots
                   WHERE id = outages.last_seen_snapshot_id
               )
               WHERE resolved_at IS NULL"""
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

    ETR is stored both as-is (raw etr column) and parsed into etr_type +
    etr_timestamp columns for efficient downstream queries.

    Args:
        conn: Active database connection.
        snapshot_id: The snapshot this outage appeared in.
        fingerprint: The outage's identity fingerprint.
        cust_affected: Number of customers affected (may be None).
        crew_status: Verbatim crew status string from Kubra (may be None).
        etr: Verbatim ETR string from Kubra (ISO, "ETR-EXP", None, or unknown).
        raw_json: Full marker JSON blob from Kubra — stored verbatim.
    """
    etr_type, etr_timestamp = parse_etr(etr)

    conn.execute(
        """INSERT INTO outage_snapshots
           (snapshot_id, fingerprint, cust_affected, crew_status,
            etr, etr_type, etr_timestamp, raw_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (snapshot_id, fingerprint, cust_affected, crew_status,
         etr, etr_type, etr_timestamp, raw_json),
    )
    conn.commit()


def record_metrics(
    conn: sqlite3.Connection,
    poll_count: int,
    error_count: int,
    markers_fetched: int,
    duration_ms: int,
    skipped: bool = False,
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
        skipped: True if this poll was skipped due to unchanged generation_path.
    """
    conn.execute(
        """INSERT INTO scraper_metrics
           (recorded_at, poll_count, error_count, markers_fetched, duration_ms, skipped)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (int(time.time()), poll_count, error_count, markers_fetched, duration_ms,
         1 if skipped else 0),
    )
    conn.commit()
