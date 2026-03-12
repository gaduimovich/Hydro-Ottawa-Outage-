"""
tests/test_analytics_queries.py — Shape contract tests for dashboard/analytics_queries.py.

Verifies that all four analytics query functions return the documented response shapes.
"""
import sqlite3
import pytest

from dashboard.analytics_queries import (
    outage_frequency,
    cause_breakdown,
    area_rankings,
    cause_filter_options,
)


@pytest.fixture
def db(tmp_path):
    """File-based SQLite connection initialized via init_db."""
    from scraper.storage import init_db
    db_path = str(tmp_path / "test_analytics.db")
    conn = init_db(db_path)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# outage_frequency
# ---------------------------------------------------------------------------

def test_outage_frequency_shape(db):
    result = outage_frequency(db, 0, 9999999999)
    assert "buckets" in result
    assert isinstance(result["buckets"], list)
    for bucket in result["buckets"]:
        assert "date" in bucket
        assert isinstance(bucket["date"], str)
        assert "count" in bucket
        assert isinstance(bucket["count"], int)


def test_outage_frequency_with_cause_code(db):
    result = outage_frequency(db, 0, 9999999999, cause_code="OH_TREE")
    assert "buckets" in result
    assert isinstance(result["buckets"], list)
    for bucket in result["buckets"]:
        assert "date" in bucket
        assert isinstance(bucket["date"], str)
        assert "count" in bucket
        assert isinstance(bucket["count"], int)


# ---------------------------------------------------------------------------
# cause_breakdown
# ---------------------------------------------------------------------------

def test_cause_breakdown_shape(db):
    result = cause_breakdown(db, 0, 9999999999)
    assert "breakdown" in result
    assert isinstance(result["breakdown"], list)
    for item in result["breakdown"]:
        assert "cause" in item
        assert "count" in item
        assert isinstance(item["count"], int)


def test_cause_breakdown_with_cause_code(db):
    result = cause_breakdown(db, 0, 9999999999, cause_code="OH_TREE")
    assert "breakdown" in result
    assert isinstance(result["breakdown"], list)


# ---------------------------------------------------------------------------
# area_rankings
# ---------------------------------------------------------------------------

def test_area_rankings_shape(db):
    result = area_rankings(db, 0, 9999999999)
    assert "rankings" in result
    assert isinstance(result["rankings"], list)
    for item in result["rankings"]:
        assert "area" in item
        assert isinstance(item["area"], str)
        assert "count" in item
        assert isinstance(item["count"], int)


def test_area_rankings_with_cause_code(db):
    result = area_rankings(db, 0, 9999999999, cause_code="OH_TREE")
    assert "rankings" in result
    assert isinstance(result["rankings"], list)


# ---------------------------------------------------------------------------
# cause_filter_options
# ---------------------------------------------------------------------------

def test_cause_filter_options_shape(db):
    result = cause_filter_options(db)
    assert "causes" in result
    assert isinstance(result["causes"], list)


def test_cause_filter_options_empty_db(db):
    result = cause_filter_options(db)
    assert result == {"causes": []}


def test_cause_filter_options_with_data(db):
    # Insert a snapshot first (required FK), then an outage with a known cause
    db.execute(
        "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (1000000, 1)"
    )
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause)
        VALUES ('fp-test-001', ?, '2026-01-01T00:00:00Z', 'OH_TREE')
        """,
        (snapshot_id,),
    )
    db.commit()
    result = cause_filter_options(db)
    assert "causes" in result
    assert "OH_TREE" in result["causes"]


# ---------------------------------------------------------------------------
# Behavioral tests — fixture helper
# ---------------------------------------------------------------------------

def seed_outage(db, fingerprint, scraped_at, cause=None, lat=None, lng=None):
    """Insert a snapshot row and an outage row in one call.

    Returns the snapshot id for the inserted snapshot.
    """
    db.execute(
        "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (?, 1)",
        (scraped_at,),
    )
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    lat_rounded = round(lat, 4) if lat is not None else None
    lng_rounded = round(lng, 4) if lng is not None else None
    db.execute(
        """
        INSERT INTO outages
            (fingerprint, first_seen_snapshot_id, start_time, cause,
             lat, lng, lat_rounded, lng_rounded)
        VALUES (?, ?, '2026-01-01T00:00:00Z', ?, ?, ?, ?, ?)
        """,
        (fingerprint, snapshot_id, cause, lat, lng, lat_rounded, lng_rounded),
    )
    db.commit()
    return snapshot_id


# ---------------------------------------------------------------------------
# outage_frequency behavioral tests
# ---------------------------------------------------------------------------

def test_outage_frequency_range_boundary(db):
    """Only outages whose first_seen_snapshot scraped_at falls within the range
    should be returned."""
    seed_outage(db, "fp-freq-001", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-freq-002", scraped_at=2000, cause="OH_TREE", lat=45.39, lng=-75.70)

    result_early = outage_frequency(db, 900, 1500)
    dates_early = [b["date"] for b in result_early["buckets"]]
    # The epoch-1000 outage is at 1970-01-01 in unixepoch; just check count
    total_early = sum(b["count"] for b in result_early["buckets"])
    assert total_early == 1, f"Expected 1 outage in [900,1500], got {total_early}"

    result_late = outage_frequency(db, 1500, 2500)
    total_late = sum(b["count"] for b in result_late["buckets"])
    assert total_late == 1, f"Expected 1 outage in [1500,2500], got {total_late}"


def test_outage_frequency_cause_filter(db):
    """Filter by cause_code returns only matching outages."""
    seed_outage(db, "fp-freq-003", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-freq-004", scraped_at=1100, cause="SW_OP", lat=45.41, lng=-75.68)

    result = outage_frequency(db, 0, 9999999999, cause_code="OH_TREE")
    total = sum(b["count"] for b in result["buckets"])
    assert total == 1, f"Expected 1 OH_TREE outage, got {total}"


# ---------------------------------------------------------------------------
# cause_breakdown behavioral tests
# ---------------------------------------------------------------------------

def test_cause_breakdown_null_becomes_unknown(db):
    """An outage with cause=NULL should appear as 'Unknown' in the breakdown."""
    seed_outage(db, "fp-cause-001", scraped_at=1000, cause=None, lat=45.39, lng=-75.70)

    result = cause_breakdown(db, 0, 9999999999)
    causes = [item["cause"] for item in result["breakdown"]]
    assert "Unknown" in causes, f"Expected 'Unknown' in {causes}"
    assert None not in causes, f"None should not appear raw in {causes}"


def test_cause_breakdown_cause_filter(db):
    """Filter by cause_code returns only that cause row."""
    seed_outage(db, "fp-cause-002", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-cause-003", scraped_at=1100, cause="SW_OP", lat=45.41, lng=-75.68)

    result = cause_breakdown(db, 0, 9999999999, cause_code="OH_TREE")
    causes = [item["cause"] for item in result["breakdown"]]
    assert causes == ["OH_TREE"], f"Expected only OH_TREE, got {causes}"


# ---------------------------------------------------------------------------
# area_rankings behavioral tests
# ---------------------------------------------------------------------------

def test_area_rankings_excludes_null_coords(db):
    """Outages with NULL lat/lng must not appear in area rankings."""
    seed_outage(db, "fp-area-001", scraped_at=1000, cause="OH_TREE", lat=None, lng=None)

    result = area_rankings(db, 0, 9999999999)
    assert result["rankings"] == [], f"Expected empty rankings, got {result['rankings']}"


def test_area_rankings_cause_filter(db):
    """Filter by cause returns only matching areas."""
    seed_outage(db, "fp-area-002", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-area-003", scraped_at=1100, cause="SW_OP", lat=45.41, lng=-75.68)

    result = area_rankings(db, 0, 9999999999, cause_code="OH_TREE")
    assert len(result["rankings"]) == 1, f"Expected 1 area, got {result['rankings']}"
    # The area label should contain the OH_TREE coords
    assert "45.39" in result["rankings"][0]["area"]


# ---------------------------------------------------------------------------
# LIMIT 500 structural test
# ---------------------------------------------------------------------------

def test_all_functions_cap_at_500(db):
    """Verify that LIMIT 500 is present in the SQL (structural test)."""
    import inspect
    from dashboard import analytics_queries as aq

    src = inspect.getsource(aq)
    assert src.count("LIMIT 500") >= 3, (
        "Expected LIMIT 500 to appear at least 3 times in analytics_queries.py "
        f"(once per stub function). Found: {src.count('LIMIT 500')}"
    )
