"""
tests/test_analytics_indexes.py — Verify analytics indexes from migration 003.

Checks that idx_outages_cause, idx_outages_resolved_at, and
idx_outage_snapshots_etr_timestamp exist after init_db() and that the
cause index is actually used in query planning.
"""
import pytest
from scraper.storage import init_db


@pytest.fixture()
def db_conn(tmp_path):
    """Open a fresh file-based DB via init_db() and return its connection."""
    path = str(tmp_path / "analytics_indexes_test.db")
    conn = init_db(path)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# Index existence tests
# ---------------------------------------------------------------------------

def test_indexes_exist(db_conn):
    """All three analytics indexes must be present after init_db()."""
    outages_indexes = {
        row[1]
        for row in db_conn.execute("PRAGMA index_list('outages')").fetchall()
    }
    assert "idx_outages_cause" in outages_indexes, (
        "idx_outages_cause missing from outages table"
    )
    assert "idx_outages_resolved_at" in outages_indexes, (
        "idx_outages_resolved_at missing from outages table"
    )

    snapshots_indexes = {
        row[1]
        for row in db_conn.execute("PRAGMA index_list('outage_snapshots')").fetchall()
    }
    assert "idx_outage_snapshots_etr_timestamp" in snapshots_indexes, (
        "idx_outage_snapshots_etr_timestamp missing from outage_snapshots table"
    )


def test_cause_index_used_in_query_plan(db_conn):
    """EXPLAIN QUERY PLAN for a cause GROUP BY should report index usage."""
    rows = db_conn.execute(
        "EXPLAIN QUERY PLAN "
        "SELECT cause, COUNT(*) FROM outages WHERE resolved_at IS NOT NULL GROUP BY cause"
    ).fetchall()
    plan_text = " ".join(str(col) for row in rows for col in row).upper()
    assert "USING INDEX" in plan_text, (
        f"Expected index usage in query plan, got: {plan_text!r}"
    )
