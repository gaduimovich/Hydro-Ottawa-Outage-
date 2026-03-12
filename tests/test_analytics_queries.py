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
