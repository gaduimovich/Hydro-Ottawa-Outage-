"""
tests/test_dashboard.py — Integration tests for the dashboard Flask API.

Tests all API endpoints: /api/timeline, /api/outage/<fp>, /api/freshness, /dashboard.
Uses tmp_path SQLite DB seeded with test data via init_db().
"""
import time
import pytest
from scraper.storage import init_db
from dashboard import create_app
from dashboard.queries import format_duration


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def seed_outage(
    conn,
    fingerprint: str,
    start_time: str,
    cause: str | None,
    is_planned: int,
    lat: float,
    lng: float,
    resolved_at: int | None,
    cust_affected: int | None,
    crew_status: str | None,
    etr: str | None,
    etr_type: str | None,
    scraped_at: int,
) -> None:
    """Insert a complete outage: snapshot + outage row + outage_snapshot row."""
    # Insert snapshot
    cur = conn.execute(
        "INSERT INTO snapshots (scraped_at, generation_path, kubra_updated_at) VALUES (?, ?, ?)",
        (scraped_at, "test_path", None),
    )
    snapshot_id = cur.lastrowid
    conn.commit()

    lat_rounded = round(lat, 4)
    lng_rounded = round(lng, 4)

    # Insert outage
    conn.execute(
        """INSERT OR IGNORE INTO outages
           (fingerprint, first_seen_snapshot_id, last_seen_snapshot_id,
            start_time, cause, is_planned, lat, lng, lat_rounded, lng_rounded,
            resolved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (fingerprint, snapshot_id, snapshot_id,
         start_time, cause, is_planned, lat, lng, lat_rounded, lng_rounded,
         resolved_at),
    )
    conn.commit()

    # Insert outage_snapshot
    conn.execute(
        """INSERT INTO outage_snapshots
           (snapshot_id, fingerprint, cust_affected, crew_status, etr, etr_type, etr_timestamp, raw_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (snapshot_id, fingerprint, cust_affected, crew_status, etr, etr_type, None, "{}"),
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def db_path(tmp_path):
    """Create an initialized SQLite DB and return its path string."""
    path = str(tmp_path / "test_outages.db")
    conn = init_db(path)
    conn.close()
    return path


@pytest.fixture()
def client(db_path):
    """Flask test client wired to the tmp DB."""
    app = create_app(db_path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture()
def seeded_client(tmp_path):
    """Client with a seeded DB for tests that need specific data."""
    path = str(tmp_path / "seeded.db")
    conn = init_db(path)

    now = int(time.time())
    # Outage 1 — recent, unplanned, resolved
    seed_outage(conn, "fp1", "2024-01-01T10:00:00", "Equipment Failure", 0,
                45.4215, -75.6972, now - 3600, 120, "Crew on site", None, "none", now - 7200)
    # Outage 2 — recent, planned
    seed_outage(conn, "fp2", "2024-01-02T10:00:00", "SO_Planned", 1,
                45.3000, -75.7000, None, 50, "Scheduled", None, "none", now - 3600)
    # Outage 3 — recent, unplanned, ongoing
    seed_outage(conn, "fp3", "2024-01-03T10:00:00", "Tree Contact", 0,
                45.5000, -75.8000, None, 200, "En route", None, "none", now - 1800)

    conn.close()
    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Tests: format_duration (unit)
# ---------------------------------------------------------------------------

def test_format_duration_resolved_hours_minutes():
    first_seen = 1000000
    resolved_at = 1000000 + 2 * 3600 + 15 * 60  # 2h 15m
    result = format_duration(first_seen, resolved_at)
    assert result == "2h 15m"


def test_format_duration_resolved_minutes_only():
    first_seen = 1000000
    resolved_at = 1000000 + 45 * 60  # 45m
    result = format_duration(first_seen, resolved_at)
    assert result == "45m"


def test_format_duration_ongoing():
    first_seen = int(time.time()) - 3 * 3600  # 3h ago
    result = format_duration(first_seen, None)
    assert result.startswith("Ongoing (")
    assert "h" in result or "m" in result


# ---------------------------------------------------------------------------
# Tests: /api/timeline
# ---------------------------------------------------------------------------

def test_timeline_returns_outages(seeded_client):
    rv = seeded_client.get("/api/timeline?range=30d")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "outages" in data
    assert len(data["outages"]) == 3


def test_timeline_default_range(seeded_client):
    """No range param defaults to 7d."""
    rv = seeded_client.get("/api/timeline")
    assert rv.status_code == 200


def test_timeline_ordered_desc(seeded_client):
    rv = seeded_client.get("/api/timeline?range=30d")
    data = rv.get_json()
    outages = data["outages"]
    # first_seen should be descending
    first_seens = [o["first_seen_at"] for o in outages]
    assert first_seens == sorted(first_seens, reverse=True)


def test_timeline_pagination(tmp_path):
    """30 outages: page=1 gets 25, page=2 gets 5, has_next correct."""
    path = str(tmp_path / "pagtest.db")
    conn = init_db(path)
    now = int(time.time())
    for i in range(30):
        seed_outage(conn, f"fp{i:03d}", f"2024-01-{i+1:02d}T10:00:00", "Fault", 0,
                    45.0, -75.0, None, 10, None, None, "none", now - i * 100)
    conn.close()

    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        rv1 = c.get("/api/timeline?range=90d&page=1")
        data1 = rv1.get_json()
        assert len(data1["outages"]) == 25
        assert data1["has_next"] is True

        rv2 = c.get("/api/timeline?range=90d&page=2")
        data2 = rv2.get_json()
        assert len(data2["outages"]) == 5
        assert data2["has_next"] is False


def test_timeline_filter_preset(tmp_path):
    """range=7d only returns recent outages."""
    path = str(tmp_path / "filtertest.db")
    conn = init_db(path)
    now = int(time.time())
    # Recent outage (1 day ago)
    seed_outage(conn, "recent", "2024-01-10T10:00:00", "Fault", 0,
                45.0, -75.0, None, 10, None, None, "none", now - 86400)
    # Old outage (30 days ago)
    seed_outage(conn, "old", "2024-01-01T10:00:00", "Fault", 0,
                45.0, -75.0, None, 10, None, None, "none", now - 30 * 86400 - 3600)
    conn.close()

    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        rv = c.get("/api/timeline?range=7d")
        data = rv.get_json()
        fps = [o["fingerprint"] for o in data["outages"]]
        assert "recent" in fps
        assert "old" not in fps


def test_timeline_filter_custom(tmp_path):
    """from/to ISO date params filter correctly."""
    path = str(tmp_path / "custom.db")
    conn = init_db(path)
    now = int(time.time())
    seed_outage(conn, "in_range", "2024-01-05T10:00:00", "Fault", 0,
                45.0, -75.0, None, 10, None, None, "none", now - 10 * 86400)
    seed_outage(conn, "out_range", "2024-01-01T10:00:00", "Fault", 0,
                45.0, -75.0, None, 10, None, None, "none", now - 60 * 86400)
    conn.close()

    import datetime
    to_date = (datetime.datetime.utcnow() - datetime.timedelta(days=5)).strftime("%Y-%m-%d")
    from_date = (datetime.datetime.utcnow() - datetime.timedelta(days=20)).strftime("%Y-%m-%d")

    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        rv = c.get(f"/api/timeline?from={from_date}&to={to_date}")
        data = rv.get_json()
        fps = [o["fingerprint"] for o in data["outages"]]
        assert "in_range" in fps
        assert "out_range" not in fps


def test_timeline_invalid_range(client):
    """Missing custom range params returns 400."""
    rv = client.get("/api/timeline?range=invalid")
    assert rv.status_code == 400


@pytest.mark.parametrize("preset", ["1h", "6h", "12h", "1d"])
def test_timeline_filter_preset_subday(seeded_client, preset):
    """Sub-day presets (1h, 6h, 12h, 1d) return 200 from /api/timeline."""
    rv = seeded_client.get(f"/api/timeline?range={preset}")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "outages" in data


def test_timeline_is_planned_field(seeded_client):
    """Timeline entries include is_planned field with correct values."""
    rv = seeded_client.get("/api/timeline?range=30d")
    data = rv.get_json()
    outages_by_fp = {o["fingerprint"]: o for o in data["outages"]}
    assert outages_by_fp["fp1"]["is_planned"] == 0
    assert outages_by_fp["fp2"]["is_planned"] == 1
    assert outages_by_fp["fp3"]["is_planned"] == 0


def test_timeline_response_shape(seeded_client):
    """Response has page, page_size keys."""
    rv = seeded_client.get("/api/timeline?range=30d")
    data = rv.get_json()
    assert "page" in data
    assert "page_size" in data


# ---------------------------------------------------------------------------
# Tests: /api/outage/<fingerprint>
# ---------------------------------------------------------------------------

def test_outage_detail(seeded_client):
    rv = seeded_client.get("/api/outage/fp1")
    assert rv.status_code == 200
    data = rv.get_json()
    assert data["fingerprint"] == "fp1"
    assert "lat" in data
    assert "lng" in data
    assert "cause" in data
    assert "crew_status" in data
    assert "cust_affected" in data
    assert "etr_type" in data
    assert "duration" in data
    assert "is_planned" in data


def test_outage_detail_not_found(client):
    rv = client.get("/api/outage/nonexistent")
    assert rv.status_code == 404


# ---------------------------------------------------------------------------
# Tests: /api/freshness
# ---------------------------------------------------------------------------

def test_freshness_endpoint(tmp_path):
    path = str(tmp_path / "fresh.db")
    conn = init_db(path)
    now = int(time.time())
    conn.execute(
        "INSERT INTO scraper_metrics (recorded_at, poll_count, error_count, markers_fetched, duration_ms) VALUES (?, ?, ?, ?, ?)",
        (now, 1, 0, 5, 1000),
    )
    conn.commit()
    conn.close()

    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        rv = c.get("/api/freshness")
        assert rv.status_code == 200
        data = rv.get_json()
        assert data["last_success_at"] == now


def test_freshness_empty(client):
    rv = client.get("/api/freshness")
    assert rv.status_code == 200
    data = rv.get_json()
    assert data["last_success_at"] is None


# ---------------------------------------------------------------------------
# Tests: /dashboard HTML page
# ---------------------------------------------------------------------------

def test_dashboard_page_returns_html(client):
    rv = client.get("/dashboard")
    assert rv.status_code == 200
    assert "text/html" in rv.content_type


# ---------------------------------------------------------------------------
# Tests: /api/analytics/* routes
# ---------------------------------------------------------------------------

def test_analytics_frequency_200(seeded_client):
    rv = seeded_client.get("/api/analytics/frequency?range=7d")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "buckets" in data
    assert isinstance(data["buckets"], list)


def test_analytics_cause_breakdown_200(seeded_client):
    rv = seeded_client.get("/api/analytics/cause-breakdown?range=7d")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "breakdown" in data
    assert isinstance(data["breakdown"], list)


def test_analytics_area_rankings_200(seeded_client):
    rv = seeded_client.get("/api/analytics/area-rankings?range=7d")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "rankings" in data
    assert isinstance(data["rankings"], list)


def test_analytics_cause_options_200(seeded_client):
    rv = seeded_client.get("/api/analytics/cause-options")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "causes" in data
    assert isinstance(data["causes"], list)


def test_analytics_frequency_with_cause_param(seeded_client):
    rv = seeded_client.get("/api/analytics/frequency?range=7d&cause=OH_TREE")
    assert rv.status_code == 200
    data = rv.get_json()
    assert "buckets" in data


def test_analytics_frequency_bad_range(client):
    rv = client.get("/api/analytics/frequency?range=invalid")
    assert rv.status_code == 400
    data = rv.get_json()
    assert "error" in data
