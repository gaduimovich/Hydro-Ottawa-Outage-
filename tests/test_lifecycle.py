"""
tests/test_lifecycle.py — Lifecycle tracking tests

Tests:
  - Resolution: outage disappears from poll -> resolved_at set
  - Reopen: resolved outage reappears -> resolved_at cleared
  - last_seen_snapshot_id updates on each poll
  - Skip-fetch: unchanged generation_path returns early
  - Skip-fetch force after 4 consecutive skips
  - Skip records metrics with skipped=1
"""
import json
import time

import pytest

from scraper.state import get_state, set_state
from scraper.storage import (
    create_snapshot,
    detect_resolutions,
    init_db,
    insert_outage_snapshot,
    record_metrics,
    upsert_outage,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_outage(conn, fingerprint: str, snapshot_id: int) -> None:
    upsert_outage(
        conn,
        fingerprint=fingerprint,
        first_seen_snapshot_id=snapshot_id,
        start_time="2024-01-01T00:00:00Z",
        cause="STORMWIND",
        lat=45.4,
        lng=-75.7,
        last_seen_snapshot_id=snapshot_id,
    )


# ---------------------------------------------------------------------------
# Resolution tests
# ---------------------------------------------------------------------------

def test_outage_gets_resolved_when_absent(tmp_path):
    """Outage not in second poll gets resolved_at set to first poll's scraped_at."""
    conn = init_db(str(tmp_path / "test.db"))

    snap1 = create_snapshot(conn, "path/1", None)
    make_outage(conn, "aaa", snap1)

    # Second poll — "aaa" no longer present
    snap2 = create_snapshot(conn, "path/2", None)
    detect_resolutions(conn, snap2, active_fingerprints=set())

    row = conn.execute("SELECT resolved_at, last_seen_snapshot_id FROM outages WHERE fingerprint='aaa'").fetchone()
    assert row[0] is not None, "resolved_at should be set"
    # resolved_at should equal scraped_at of snap1 (last_seen)
    snap1_scraped_at = conn.execute("SELECT scraped_at FROM snapshots WHERE id=?", (snap1,)).fetchone()[0]
    assert row[0] == snap1_scraped_at


def test_outage_stays_unresolved_when_present(tmp_path):
    """Outage in current poll's active fingerprints keeps resolved_at NULL."""
    conn = init_db(str(tmp_path / "test.db"))

    snap1 = create_snapshot(conn, "path/1", None)
    make_outage(conn, "bbb", snap1)

    snap2 = create_snapshot(conn, "path/2", None)
    detect_resolutions(conn, snap2, active_fingerprints={"bbb"})

    row = conn.execute("SELECT resolved_at FROM outages WHERE fingerprint='bbb'").fetchone()
    assert row[0] is None, "resolved_at should remain NULL"


# ---------------------------------------------------------------------------
# Reopen tests
# ---------------------------------------------------------------------------

def test_reopen_clears_resolved_at(tmp_path):
    """Outage resolved then reappearing gets resolved_at cleared."""
    conn = init_db(str(tmp_path / "test.db"))

    snap1 = create_snapshot(conn, "path/1", None)
    make_outage(conn, "ccc", snap1)

    snap2 = create_snapshot(conn, "path/2", None)
    detect_resolutions(conn, snap2, active_fingerprints=set())  # resolve it

    resolved = conn.execute("SELECT resolved_at FROM outages WHERE fingerprint='ccc'").fetchone()[0]
    assert resolved is not None, "should be resolved after snap2"

    # Third poll — outage reappears
    snap3 = create_snapshot(conn, "path/3", None)
    upsert_outage(
        conn,
        fingerprint="ccc",
        first_seen_snapshot_id=snap1,  # keeps original first_seen
        start_time="2024-01-01T00:00:00Z",
        cause="STORMWIND",
        lat=45.4,
        lng=-75.7,
        last_seen_snapshot_id=snap3,
    )

    row = conn.execute("SELECT resolved_at, last_seen_snapshot_id FROM outages WHERE fingerprint='ccc'").fetchone()
    assert row[0] is None, "resolved_at should be cleared on reopen"
    assert row[1] == snap3, "last_seen_snapshot_id should update to snap3"


# ---------------------------------------------------------------------------
# last_seen_snapshot_id update test
# ---------------------------------------------------------------------------

def test_last_seen_updates_each_poll(tmp_path):
    """last_seen_snapshot_id advances with each poll where outage is active."""
    conn = init_db(str(tmp_path / "test.db"))

    snap1 = create_snapshot(conn, "path/1", None)
    make_outage(conn, "ddd", snap1)

    snap2 = create_snapshot(conn, "path/2", None)
    upsert_outage(
        conn,
        fingerprint="ddd",
        first_seen_snapshot_id=snap1,
        start_time="2024-01-01T00:00:00Z",
        cause="STORMWIND",
        lat=45.4,
        lng=-75.7,
        last_seen_snapshot_id=snap2,
    )

    row = conn.execute("SELECT last_seen_snapshot_id FROM outages WHERE fingerprint='ddd'").fetchone()
    assert row[0] == snap2


# ---------------------------------------------------------------------------
# Skip-fetch tests (via run_once)
# ---------------------------------------------------------------------------

def _make_run_once_deps(tmp_path, httpx_mock):
    """Return (db_path, client, conn) with HTTP mocks set up for one bootstrap."""
    from scraper.kubra_client import KubraClient

    db_path = str(tmp_path / "skip.db")
    conn = init_db(db_path)
    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    return db_path, client, conn


INSTANCE_ID = "11111111-1111-1111-1111-111111111111"
VIEW_ID = "22222222-2222-2222-2222-222222222222"
DEPLOYMENT_ID = "33333333-3333-3333-3333-333333333333"
REPORT_UUID = "44444444-4444-4444-4444-444444444444"
GEN_PATH = "data/2026/03/11/14"

BOOTSTRAP_HTML = f"""
<html><body>
<script>
window.__kubra__ = {{
  "instanceId": "{INSTANCE_ID}",
  "viewId": "{VIEW_ID}"
}};
</script>
</body></html>
"""

CLUSTER_TEMPLATE = f"cluster-data/{{qkh}}/intid/{GEN_PATH}"

CURRENT_STATE_RESP = {
    "stormcenterDeploymentId": DEPLOYMENT_ID,
    "data": {
        "interval_generation_data": GEN_PATH,
        "cluster_interval_generation_data": CLUSTER_TEMPLATE,
    },
    "updatedAt": 1773260000000,
}

CONFIG_RESP = {
    "config": {
        "layers": {
            "data": {
                "interval_generation_data": [
                    {"id": REPORT_UUID, "type": "CLUSTER_LAYER_V2"},
                ]
            }
        }
    }
}


def _mock_full_cycle(httpx_mock, gen_path: str = GEN_PATH):
    """Add mocks for a complete scrape cycle with no outage markers."""
    import mercantile

    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text=BOOTSTRAP_HTML,
        status_code=200,
    )
    cluster_tmpl = f"cluster-data/{{qkh}}/intid/{gen_path}"
    state_json = {
        "stormcenterDeploymentId": DEPLOYMENT_ID,
        "data": {
            "interval_generation_data": gen_path,
            "cluster_interval_generation_data": cluster_tmpl,
        },
        "updatedAt": 1773260000000,
    }
    httpx_mock.add_response(
        url=f"https://kubra.io/stormcenter/api/v1/stormcenters/{INSTANCE_ID}/views/{VIEW_ID}/currentState?preview=false",
        json=state_json,
        status_code=200,
    )
    httpx_mock.add_response(
        url=f"https://kubra.io/stormcenter/api/v1/stormcenters/{INSTANCE_ID}/views/{VIEW_ID}/configuration/{DEPLOYMENT_ID}?preview=false",
        json=CONFIG_RESP,
        status_code=200,
    )
    OTTAWA_BBOX = (-76.4, 45.1, -75.0, 45.7)
    tiles = list(mercantile.tiles(*OTTAWA_BBOX, zooms=11))
    quadkeys = [mercantile.quadkey(t) for t in tiles]
    for qk in quadkeys:
        qkh = qk[-3:][::-1]
        base = cluster_tmpl.replace("{qkh}", qkh)
        url = f"https://kubra.io/{base}/public/{REPORT_UUID}/{qk}.json"
        httpx_mock.add_response(url=url, status_code=404)


def test_skip_fetch_unchanged_path(tmp_path, httpx_mock):
    """Unchanged generation_path returns early without fetching tiles."""
    from run_scraper import run_once
    from scraper.kubra_client import KubraClient

    db_path = str(tmp_path / "skip.db")
    conn = init_db(db_path)

    # First call — full fetch, seeds last_generation_path
    _mock_full_cycle(httpx_mock, GEN_PATH)
    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    run_once(db_path=db_path, client=client, conn=conn)

    # Second call — same generation_path: should skip
    # Only bootstrap + currentState requests needed (no config/tiles)
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text=BOOTSTRAP_HTML,
        status_code=200,
    )
    state_json = {
        "stormcenterDeploymentId": DEPLOYMENT_ID,
        "data": {
            "interval_generation_data": GEN_PATH,
        },
        "updatedAt": 1773260000000,
    }
    httpx_mock.add_response(
        url=f"https://kubra.io/stormcenter/api/v1/stormcenters/{INSTANCE_ID}/views/{VIEW_ID}/currentState?preview=false",
        json=state_json,
        status_code=200,
    )

    client2 = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    run_once(db_path=db_path, client=client2, conn=conn)

    # The skip metrics row should exist
    row = conn.execute(
        "SELECT skipped FROM scraper_metrics ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert row is not None
    assert row[0] == 1, f"Expected skipped=1, got {row[0]}"


def test_skip_fetch_force_after_4_consecutive(tmp_path, httpx_mock):
    """After 4 consecutive skips, the 5th call forces a full fetch."""
    from run_scraper import run_once
    from scraper.kubra_client import KubraClient

    db_path = str(tmp_path / "skip4.db")
    conn = init_db(db_path)

    # First call — full fetch
    _mock_full_cycle(httpx_mock, GEN_PATH)
    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    run_once(db_path=db_path, client=client, conn=conn)

    # Calls 2-5 with same path: 4 skips
    for _ in range(4):
        httpx_mock.add_response(
            url="https://outages.hydroottawa.com",
            text=BOOTSTRAP_HTML,
            status_code=200,
        )
        state_json = {
            "stormcenterDeploymentId": DEPLOYMENT_ID,
            "data": {
                "interval_generation_data": GEN_PATH,
            },
            "updatedAt": 1773260000000,
        }
        httpx_mock.add_response(
            url=f"https://kubra.io/stormcenter/api/v1/stormcenters/{INSTANCE_ID}/views/{VIEW_ID}/currentState?preview=false",
            json=state_json,
            status_code=200,
        )
        c = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
        run_once(db_path=db_path, client=c, conn=conn)

    skips = conn.execute("SELECT COUNT(*) FROM scraper_metrics WHERE skipped=1").fetchone()[0]
    assert skips == 4

    # 6th call (force-fetch after 4 skips): full cycle required
    _mock_full_cycle(httpx_mock, GEN_PATH)
    c = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    run_once(db_path=db_path, client=c, conn=conn)

    # consecutive_skips should be reset
    consecutive = get_state(conn, "consecutive_skips")
    assert consecutive == "0"


def test_skip_fetch_changed_path_does_full_fetch(tmp_path, httpx_mock):
    """Changed generation_path resets counter and does full fetch."""
    from run_scraper import run_once
    from scraper.kubra_client import KubraClient

    db_path = str(tmp_path / "skip_chg.db")
    conn = init_db(db_path)

    # First call
    _mock_full_cycle(httpx_mock, GEN_PATH)
    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    run_once(db_path=db_path, client=client, conn=conn)

    # Second call with different path — must do full fetch
    new_path = "data/new-gen-path"
    _mock_full_cycle(httpx_mock, new_path)
    client2 = KubraClient(throttle_min_ms=0, throttle_max_ms=0)
    run_once(db_path=db_path, client=client2, conn=conn)

    # consecutive_skips should be 0
    consecutive = get_state(conn, "consecutive_skips")
    assert consecutive == "0"

    # No skipped metrics
    skips = conn.execute("SELECT COUNT(*) FROM scraper_metrics WHERE skipped=1").fetchone()[0]
    assert skips == 0
