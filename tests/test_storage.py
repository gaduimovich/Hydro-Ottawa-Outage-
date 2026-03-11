"""
Tests for scraper/storage.py and scraper/state.py

Covers requirements SCRP-05 (scraper_state persistence) and
SCRP-11 (raw Kubra values stored verbatim).
"""
import json
import sqlite3
import pytest

from scraper.storage import (
    init_db,
    create_snapshot,
    upsert_outage,
    insert_outage_snapshot,
    record_metrics,
)
from scraper.state import get_state, set_state


# ---- scraper_state tests (SCRP-05) ----

def test_state_persistence(db_conn):
    """set_state then get_state returns the same value."""
    set_state(db_conn, "instance_id", "abc-123")
    assert get_state(db_conn, "instance_id") == "abc-123"


def test_state_survives_restart(tmp_path):
    """State persists across connection close and reopen."""
    db_path = str(tmp_path / "restart_test.db")
    conn = init_db(db_path)
    set_state(conn, "last_generation_path", "/some/path/v2")
    conn.close()

    conn2 = init_db(db_path)
    assert get_state(conn2, "last_generation_path") == "/some/path/v2"
    conn2.close()


def test_state_missing_key(db_conn):
    """get_state returns None for a key that was never set."""
    assert get_state(db_conn, "nonexistent_key") is None


def test_state_overwrite(db_conn):
    """set_state updates existing key (INSERT OR REPLACE)."""
    set_state(db_conn, "deployment_id", "old-value")
    set_state(db_conn, "deployment_id", "new-value")
    assert get_state(db_conn, "deployment_id") == "new-value"


# ---- snapshots tests ----

def test_create_snapshot(db_conn):
    """create_snapshot returns an integer id and the row exists."""
    snap_id = create_snapshot(db_conn, "/data/path/v1", kubra_updated_at=1710000000000)
    assert isinstance(snap_id, int)
    assert snap_id > 0

    row = db_conn.execute(
        "SELECT generation_path, kubra_updated_at FROM snapshots WHERE id = ?",
        (snap_id,),
    ).fetchone()
    assert row is not None
    assert row[0] == "/data/path/v1"
    assert row[1] == 1710000000000


def test_create_snapshot_no_kubra_timestamp(db_conn):
    """create_snapshot works when kubra_updated_at is None."""
    snap_id = create_snapshot(db_conn, "/data/path/v2", kubra_updated_at=None)
    assert isinstance(snap_id, int)
    row = db_conn.execute(
        "SELECT kubra_updated_at FROM snapshots WHERE id = ?", (snap_id,)
    ).fetchone()
    assert row[0] is None


# ---- outages tests ----

def test_upsert_outage_idempotent(db_conn):
    """Inserting the same fingerprint twice produces only one row."""
    snap_id = create_snapshot(db_conn, "/path", None)
    upsert_outage(
        db_conn,
        fingerprint="fp001",
        first_seen_snapshot_id=snap_id,
        start_time="2026-03-11T14:00:00Z",
        cause="STORMWIND",
        lat=45.3895,
        lng=-75.6972,
    )
    upsert_outage(
        db_conn,
        fingerprint="fp001",
        first_seen_snapshot_id=snap_id,
        start_time="2026-03-11T14:00:00Z",
        cause="STORMWIND",
        lat=45.3895,
        lng=-75.6972,
    )
    count = db_conn.execute(
        "SELECT COUNT(*) FROM outages WHERE fingerprint = 'fp001'"
    ).fetchone()[0]
    assert count == 1


def test_upsert_outage_planned(db_conn):
    """Outage with cause starting 'SO_' has is_planned=1."""
    snap_id = create_snapshot(db_conn, "/path", None)
    upsert_outage(
        db_conn,
        fingerprint="fp_planned",
        first_seen_snapshot_id=snap_id,
        start_time="2026-03-11T14:00:00Z",
        cause="SO_MAINTENANCE",
        lat=45.3895,
        lng=-75.6972,
    )
    row = db_conn.execute(
        "SELECT is_planned FROM outages WHERE fingerprint = 'fp_planned'"
    ).fetchone()
    assert row[0] == 1


def test_upsert_outage_unplanned(db_conn):
    """Outage with cause not starting 'SO_' has is_planned=0."""
    snap_id = create_snapshot(db_conn, "/path", None)
    upsert_outage(
        db_conn,
        fingerprint="fp_unplanned",
        first_seen_snapshot_id=snap_id,
        start_time="2026-03-11T14:00:00Z",
        cause="STORMWIND",
        lat=45.3895,
        lng=-75.6972,
    )
    row = db_conn.execute(
        "SELECT is_planned FROM outages WHERE fingerprint = 'fp_unplanned'"
    ).fetchone()
    assert row[0] == 0


def test_upsert_outage_lat_lng_rounded(db_conn):
    """lat_rounded and lng_rounded are rounded to 4 decimal places."""
    snap_id = create_snapshot(db_conn, "/path", None)
    upsert_outage(
        db_conn,
        fingerprint="fp_rounded",
        first_seen_snapshot_id=snap_id,
        start_time="2026-03-11T14:00:00Z",
        cause=None,
        lat=45.38951234,
        lng=-75.69728765,
    )
    row = db_conn.execute(
        "SELECT lat_rounded, lng_rounded FROM outages WHERE fingerprint = 'fp_rounded'"
    ).fetchone()
    assert row[0] == round(45.38951234, 4)
    assert row[1] == round(-75.69728765, 4)


# ---- outage_snapshots tests (SCRP-11) ----

def test_raw_verbatim_storage(db_conn, sample_marker_json):
    """raw_json is stored and retrieved verbatim (byte-for-byte identical)."""
    snap_id = create_snapshot(db_conn, "/path", None)
    upsert_outage(
        db_conn, "fp_raw", snap_id, "2026-03-11T14:00:00Z", "STORMWIND", 45.0, -75.0
    )
    insert_outage_snapshot(
        db_conn,
        snapshot_id=snap_id,
        fingerprint="fp_raw",
        cust_affected=42,
        crew_status="ENROUTE",
        etr="2026-03-11T18:00:00Z",
        raw_json=sample_marker_json,
    )
    row = db_conn.execute(
        "SELECT raw_json FROM outage_snapshots WHERE snapshot_id = ? AND fingerprint = 'fp_raw'",
        (snap_id,),
    ).fetchone()
    assert row[0] == sample_marker_json


def test_etr_variants(db_conn):
    """All ETR variants are stored without error and retrieved correctly.

    SCRP-11: ETR values of all formats (ISO, ETR-EXP, null, unknown) are
    stored without exception.
    """
    snap_id = create_snapshot(db_conn, "/path", None)
    etr_cases = [
        ("fp_etr_iso", "2026-03-11T18:00:00Z"),
        ("fp_etr_exp", "ETR-EXP"),
        ("fp_etr_null", None),
        ("fp_etr_unknown", "UNKNOWN_FORMAT_XYZ"),
    ]
    for fp, etr_value in etr_cases:
        upsert_outage(db_conn, fp, snap_id, "2026-03-11T14:00:00Z", "CAUSE", 45.0, -75.0)
        insert_outage_snapshot(
            db_conn,
            snapshot_id=snap_id,
            fingerprint=fp,
            cust_affected=1,
            crew_status="DISPATCHED",
            etr=etr_value,
            raw_json=json.dumps({"etr": etr_value}),
        )

    # Verify each was stored correctly
    for fp, etr_value in etr_cases:
        row = db_conn.execute(
            "SELECT etr FROM outage_snapshots WHERE snapshot_id = ? AND fingerprint = ?",
            (snap_id, fp),
        ).fetchone()
        assert row[0] == etr_value, f"ETR mismatch for {fp}: expected {etr_value!r}, got {row[0]!r}"


# ---- scraper_metrics tests ----

def test_record_metrics(db_conn):
    """record_metrics inserts a row that can be read back."""
    record_metrics(db_conn, poll_count=5, error_count=1, markers_fetched=23, duration_ms=4500)
    row = db_conn.execute(
        "SELECT poll_count, error_count, markers_fetched, duration_ms FROM scraper_metrics"
    ).fetchone()
    assert row[0] == 5
    assert row[1] == 1
    assert row[2] == 23
    assert row[3] == 4500


# ---- WAL mode test ----

def test_wal_mode_enabled(tmp_path):
    """init_db enables WAL journal mode."""
    db_path = str(tmp_path / "wal_test.db")
    conn = init_db(db_path)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    conn.close()
    assert mode == "wal"


def test_foreign_keys_enabled(db_conn):
    """init_db enables foreign key enforcement."""
    fk = db_conn.execute("PRAGMA foreign_keys").fetchone()[0]
    assert fk == 1
