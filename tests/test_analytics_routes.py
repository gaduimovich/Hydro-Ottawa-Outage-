"""
tests/test_analytics_routes.py — Integration tests for new analytics API routes.

Tests:
  GET /api/analytics/duration-histogram  — returns 200 with {"buckets": [...]}
  GET /api/analytics/daily-counts        — returns 200 with {"days": [...]}
"""
import pytest

from dashboard import create_app
from scraper.storage import init_db


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def app(tmp_path):
    db_path = str(tmp_path / "test_routes.db")
    conn = init_db(db_path)
    # Seed some data: one resolved outage in a snapshot
    conn.execute("INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (1000000, 1)")
    snapshot_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.execute(
        """
        INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause, resolved_at)
        VALUES ('fp-route-001', ?, '2026-01-01T00:00:00Z', 'OH_TREE', 1003600)
        """,
        (snapshot_id,),
    )
    conn.commit()
    conn.close()

    flask_app = create_app(db_path=db_path)
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


# ---------------------------------------------------------------------------
# /api/analytics/duration-histogram
# ---------------------------------------------------------------------------


def test_duration_histogram_route(client):
    """GET /api/analytics/duration-histogram?range=30d returns 200 with buckets array."""
    resp = client.get("/api/analytics/duration-histogram?range=30d")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "buckets" in data
    assert isinstance(data["buckets"], list)
    assert len(data["buckets"]) == 5
    for bucket in data["buckets"]:
        assert "label" in bucket
        assert "count" in bucket


def test_duration_histogram_route_with_cause(client):
    """GET /api/analytics/duration-histogram?range=30d&cause=OH_TREE returns filtered results."""
    resp = client.get("/api/analytics/duration-histogram?range=30d&cause=OH_TREE")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "buckets" in data
    assert len(data["buckets"]) == 5


# ---------------------------------------------------------------------------
# /api/analytics/daily-counts
# ---------------------------------------------------------------------------


def test_daily_counts_route(client):
    """GET /api/analytics/daily-counts?range=30d returns 200 with days array."""
    resp = client.get("/api/analytics/daily-counts?range=30d")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "days" in data
    assert isinstance(data["days"], list)


def test_daily_counts_route_with_cause(client):
    """GET /api/analytics/daily-counts?range=30d&cause=OH_TREE returns filtered results."""
    resp = client.get("/api/analytics/daily-counts?range=30d&cause=OH_TREE")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "days" in data
    assert isinstance(data["days"], list)


# ---------------------------------------------------------------------------
# /api/analytics/etr-accuracy
# ---------------------------------------------------------------------------


def test_api_etr_accuracy_200(client):
    """GET /api/analytics/etr-accuracy?range=90d returns 200 with coverage and points keys."""
    resp = client.get("/api/analytics/etr-accuracy?range=90d")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "coverage" in data, f"Missing 'coverage' key in {data}"
    assert "points" in data, f"Missing 'points' key in {data}"
    cov = data["coverage"]
    assert "n" in cov
    assert "m" in cov
    assert "pct" in cov
    assert isinstance(data["points"], list)
