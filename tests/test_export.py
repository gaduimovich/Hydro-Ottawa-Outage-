"""
tests/test_export.py — Integration tests for CSV and JSON export endpoints.

Tests:
  GET /api/export/csv  — streaming CSV download
  GET /api/export/json — streaming JSON download

Both endpoints respect cause filter and date range params, return proper
Content-Disposition headers, and handle empty results and invalid params.
"""
import csv
import io
import json
import time

import pytest

from dashboard import create_app
from scraper.storage import init_db


# ---------------------------------------------------------------------------
# Helpers (reused from test_dashboard.py)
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
    cur = conn.execute(
        "INSERT INTO snapshots (scraped_at, generation_path, kubra_updated_at) VALUES (?, ?, ?)",
        (scraped_at, "test_path", None),
    )
    snapshot_id = cur.lastrowid
    conn.commit()

    lat_rounded = round(lat, 4)
    lng_rounded = round(lng, 4)

    conn.execute(
        """INSERT OR IGNORE INTO outages
           (fingerprint, first_seen_snapshot_id, last_seen_snapshot_id,
            start_time, cause, is_planned, lat, lng, lat_rounded, lng_rounded,
            resolved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            fingerprint, snapshot_id, snapshot_id,
            start_time, cause, is_planned, lat, lng, lat_rounded, lng_rounded,
            resolved_at,
        ),
    )
    conn.commit()

    conn.execute(
        """INSERT INTO outage_snapshots
           (snapshot_id, fingerprint, cust_affected, crew_status, etr, etr_type, etr_timestamp, raw_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (snapshot_id, fingerprint, cust_affected, crew_status, etr, etr_type, None, "{}"),
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Expected CSV columns
# ---------------------------------------------------------------------------

EXPECTED_CSV_COLUMNS = [
    "fingerprint",
    "start_time",
    "cause",
    "is_planned",
    "lat",
    "lng",
    "resolved_at",
    "first_seen_at",
    "cust_affected",
    "crew_status",
    "etr",
    "etr_type",
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def seeded_client(tmp_path):
    """Client with seeded DB: two OH_TREE outages, one OH_WEATHER outage."""
    path = str(tmp_path / "export_test.db")
    conn = init_db(path)

    now = int(time.time())

    # Outage 1 — OH_TREE, 1 day ago (within 7d range)
    seed_outage(
        conn, "tree1", "2024-01-01T10:00:00", "OH_TREE", 0,
        45.4215, -75.6972, now - 1800, 120, "Crew on site", None, "none",
        now - 86400,
    )
    # Outage 2 — OH_TREE, 2 days ago (within 7d range)
    seed_outage(
        conn, "tree2", "2024-01-02T10:00:00", "OH_TREE", 0,
        45.3000, -75.7000, None, 50, "En route", None, "none",
        now - 2 * 86400,
    )
    # Outage 3 — OH_WEATHER, 3 days ago (within 7d range)
    seed_outage(
        conn, "weather1", "2024-01-03T10:00:00", "OH_WEATHER", 0,
        45.5000, -75.8000, None, 200, "Scheduled", None, "none",
        now - 3 * 86400,
    )

    conn.close()
    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture()
def empty_client(tmp_path):
    """Client with empty DB — no outages."""
    path = str(tmp_path / "empty_export.db")
    conn = init_db(path)
    conn.close()
    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture()
def date_range_client(tmp_path):
    """Client with outages at different times to test date range exclusion."""
    path = str(tmp_path / "daterange_export.db")
    conn = init_db(path)

    now = int(time.time())

    # Recent outage (1 day ago — within 7d)
    seed_outage(
        conn, "recent", "2024-01-10T10:00:00", "OH_TREE", 0,
        45.0, -75.0, None, 10, None, None, "none",
        now - 86400,
    )
    # Old outage (20 days ago — outside 7d range)
    seed_outage(
        conn, "old", "2024-01-01T10:00:00", "OH_TREE", 0,
        45.0, -75.0, None, 10, None, None, "none",
        now - 20 * 86400,
    )

    conn.close()
    app = create_app(path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


# ---------------------------------------------------------------------------
# CSV endpoint tests
# ---------------------------------------------------------------------------

def test_export_csv_200(seeded_client):
    """GET /api/export/csv?range=7d returns 200."""
    rv = seeded_client.get("/api/export/csv?range=7d")
    assert rv.status_code == 200


def test_export_csv_content_type(seeded_client):
    """Response has text/csv content-type."""
    rv = seeded_client.get("/api/export/csv?range=7d")
    assert "text/csv" in rv.content_type


def test_export_csv_content_disposition(seeded_client):
    """Response has Content-Disposition: attachment; filename=outages.csv."""
    rv = seeded_client.get("/api/export/csv?range=7d")
    cd = rv.headers.get("Content-Disposition", "")
    assert "attachment" in cd
    assert "outages.csv" in cd


def test_export_csv_columns(seeded_client):
    """First line of CSV body contains expected column headers."""
    rv = seeded_client.get("/api/export/csv?range=7d")
    body = rv.data.decode("utf-8")
    reader = csv.reader(io.StringIO(body))
    header = next(reader)
    for col in EXPECTED_CSV_COLUMNS:
        assert col in header, f"Expected column '{col}' in CSV header {header}"


def test_export_csv_cause_filter(seeded_client):
    """With cause=OH_WEATHER, only the weather outage appears in CSV."""
    rv = seeded_client.get("/api/export/csv?range=7d&cause=OH_WEATHER")
    assert rv.status_code == 200
    body = rv.data.decode("utf-8")
    lines = [line for line in body.splitlines() if line.strip()]
    # Header + 1 data row
    assert len(lines) == 2
    assert "weather1" in body
    assert "tree1" not in body
    assert "tree2" not in body


def test_export_csv_date_filter(date_range_client):
    """Outages outside the 7d range are excluded from CSV."""
    rv = date_range_client.get("/api/export/csv?range=7d")
    assert rv.status_code == 200
    body = rv.data.decode("utf-8")
    assert "recent" in body
    assert "old" not in body


# ---------------------------------------------------------------------------
# JSON endpoint tests
# ---------------------------------------------------------------------------

def test_export_json_200(seeded_client):
    """GET /api/export/json?range=7d returns 200."""
    rv = seeded_client.get("/api/export/json?range=7d")
    assert rv.status_code == 200


def test_export_json_content_type(seeded_client):
    """Response has application/json content-type."""
    rv = seeded_client.get("/api/export/json?range=7d")
    assert "application/json" in rv.content_type


def test_export_json_content_disposition(seeded_client):
    """Response has Content-Disposition: attachment; filename=outages.json."""
    rv = seeded_client.get("/api/export/json?range=7d")
    cd = rv.headers.get("Content-Disposition", "")
    assert "attachment" in cd
    assert "outages.json" in cd


def test_export_json_valid_array(seeded_client):
    """Response body parses as a JSON array of objects with expected keys."""
    rv = seeded_client.get("/api/export/json?range=7d")
    data = json.loads(rv.data)
    assert isinstance(data, list)
    assert len(data) == 3
    for item in data:
        assert isinstance(item, dict)
        for col in EXPECTED_CSV_COLUMNS:
            assert col in item, f"Expected key '{col}' in JSON object {list(item.keys())}"


def test_export_json_cause_filter(seeded_client):
    """With cause=OH_TREE, only tree outages appear in JSON."""
    rv = seeded_client.get("/api/export/json?range=7d&cause=OH_TREE")
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert isinstance(data, list)
    assert len(data) == 2
    fingerprints = [item["fingerprint"] for item in data]
    assert "tree1" in fingerprints
    assert "tree2" in fingerprints
    assert "weather1" not in fingerprints


# ---------------------------------------------------------------------------
# Empty result tests
# ---------------------------------------------------------------------------

def test_export_empty_result_csv(empty_client):
    """Empty DB returns header-only CSV (no data rows)."""
    rv = empty_client.get("/api/export/csv?range=7d")
    assert rv.status_code == 200
    body = rv.data.decode("utf-8")
    lines = [line for line in body.splitlines() if line.strip()]
    # Only header row, no data rows
    assert len(lines) == 1
    reader = csv.reader(io.StringIO(body))
    header = next(reader)
    assert len(header) > 0


def test_export_empty_result_json(empty_client):
    """Empty DB returns valid empty JSON array."""
    rv = empty_client.get("/api/export/json?range=7d")
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert isinstance(data, list)
    assert len(data) == 0


# ---------------------------------------------------------------------------
# Invalid params tests
# ---------------------------------------------------------------------------

def test_export_invalid_range_csv(empty_client):
    """Invalid range param returns 400 for CSV endpoint."""
    rv = empty_client.get("/api/export/csv?range=INVALID")
    assert rv.status_code == 400


def test_export_invalid_range_json(empty_client):
    """Invalid range param returns 400 for JSON endpoint."""
    rv = empty_client.get("/api/export/json?range=INVALID")
    assert rv.status_code == 400
