"""
run_scraper.py — Single-run Hydro Ottawa outage scraper entrypoint.

Executes the full Kubra discovery chain:
  bootstrap -> currentState -> configuration -> tiles -> SQLite

Usage:
    uv run python run_scraper.py [--db-path PATH] [--verbose]
"""
import argparse
import hashlib
import json
import logging
import os
import sys
import time

from dotenv import load_dotenv

from scraper.kubra_client import BootstrapError, KubraClient
from scraper.state import get_state, set_state
from scraper.storage import (
    create_snapshot,
    detect_resolutions,
    init_db,
    insert_outage_snapshot,
    record_metrics,
    upsert_outage,
)

logger = logging.getLogger(__name__)


def _decode_polyline_point(encoded: str) -> tuple[float, float]:
    """Decode the first point from a Google-encoded polyline string."""
    i, lat, lng = 0, 0, 0
    for _ in range(2):
        shift, result = 0, 0
        while True:
            b = ord(encoded[i]) - 63
            i += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        delta = ~(result >> 1) if result & 1 else result >> 1
        if _ == 0:
            lat += delta
        else:
            lng += delta
    return lat / 1e5, lng / 1e5


def make_fingerprint(start_time: str, cause: str | None, lat: float, lng: float) -> str:
    """Generate a 16-char hex fingerprint from (start_time, cause, lat, lng).

    Lat/lng are rounded to 4 decimal places before hashing to tolerate minor
    GPS drift between observations of the same physical outage.
    """
    lat_r = round(lat, 4)
    lng_r = round(lng, 4)
    raw = f"{start_time}|{cause}|{lat_r}|{lng_r}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def run_once(
    db_path: str,
    client: KubraClient,
    conn=None,
) -> None:
    """Execute one full scrape cycle and store results in SQLite.

    This function is the core pipeline — broken out from main() for testability.
    It raises BootstrapError (or other exceptions) after recording failure
    metrics so callers can observe the error.

    Args:
        db_path: Path to the SQLite database file.
        client: Initialised KubraClient instance.
        conn: Optional pre-opened DB connection (used in tests). If None,
              opens a new connection via init_db(db_path).
    """
    start_epoch = time.time()
    owns_conn = conn is None
    if owns_conn:
        conn = init_db(db_path)

    markers_fetched = 0

    try:
        # ------------------------------------------------------------------
        # Step 1: Bootstrap — always required, never use cached fallback
        # ------------------------------------------------------------------
        logger.info("Bootstrap: fetching instanceId/viewId from Hydro Ottawa page")
        instance_id, view_id = client.bootstrap()
        set_state(conn, "instance_id", instance_id)
        set_state(conn, "view_id", view_id)
        logger.info("Bootstrap: instanceId=%s viewId=%s", instance_id, view_id)

        # ------------------------------------------------------------------
        # Step 2: currentState — get deploymentId and generation path
        # ------------------------------------------------------------------
        logger.info("currentState: fetching deployment info")
        state = client.fetch_current_state(instance_id, view_id)
        deployment_id = state["deployment_id"]
        generation_path = state["generation_path"]
        cluster_template = state.get("cluster_generation_template") or generation_path
        updated_at = state.get("updated_at")

        set_state(conn, "deployment_id", deployment_id)

        # ------------------------------------------------------------------
        # Skip-fetch optimization: skip full fetch if generation_path unchanged
        # ------------------------------------------------------------------
        cached_path = get_state(conn, "last_generation_path")
        consecutive_skips = int(get_state(conn, "consecutive_skips") or "0")

        set_state(conn, "last_generation_path", generation_path)

        if generation_path == cached_path and consecutive_skips < 4:
            set_state(conn, "consecutive_skips", str(consecutive_skips + 1))
            duration_ms = int((time.time() - start_epoch) * 1000)
            record_metrics(
                conn,
                poll_count=1,
                error_count=0,
                markers_fetched=0,
                duration_ms=duration_ms,
                skipped=True,
            )
            logger.info(
                "Skip-fetch: generation_path unchanged (%s), skip %d/4",
                generation_path,
                consecutive_skips + 1,
            )
            return

        # Reset consecutive skip counter on changed path or forced fetch
        set_state(conn, "consecutive_skips", "0")

        logger.info(
            "currentState: deploymentId=%s generationPath=%s",
            deployment_id,
            generation_path,
        )

        # ------------------------------------------------------------------
        # Step 3: Configuration — get report UUIDs
        # ------------------------------------------------------------------
        logger.info("configuration: fetching report UUIDs")
        config = client.fetch_configuration(instance_id, view_id, deployment_id)
        report_uuids = config["report_uuids"]

        for i, uuid in enumerate(report_uuids):
            set_state(conn, f"report_uuid_{i}", uuid)
        logger.info("configuration: %d report UUID(s)", len(report_uuids))

        # ------------------------------------------------------------------
        # Step 4: Create snapshot row
        # ------------------------------------------------------------------
        snapshot_id = create_snapshot(conn, generation_path, updated_at)
        logger.info("Snapshot created: id=%d", snapshot_id)

        # ------------------------------------------------------------------
        # Step 5: Fetch tiles for each report UUID
        # ------------------------------------------------------------------
        quadkeys = client.get_ottawa_quadkeys()
        logger.debug("Fetching %d quadkey tiles", len(quadkeys))

        all_markers: list[dict] = []
        for report_uuid in report_uuids:
            markers = client.fetch_all_tiles(cluster_template, report_uuid, quadkeys)
            all_markers.extend(markers)

        markers_fetched = len(all_markers)

        # ------------------------------------------------------------------
        # Step 6: Persist markers
        # ------------------------------------------------------------------
        active_fingerprints: set[str] = set()
        for marker in all_markers:
            desc = marker.get("desc", {})

            # Decode lat/lng from encoded polyline in geom.p
            lat, lng = None, None
            geom_points = marker.get("geom", {}).get("p", [])
            if geom_points:
                lat, lng = _decode_polyline_point(geom_points[0])

            start_time = desc.get("start_time", "")
            cause_obj = desc.get("cause")
            cause = cause_obj.get("orig") if isinstance(cause_obj, dict) else cause_obj
            cust_a = desc.get("cust_a", {})
            cust_affected = cust_a.get("val") if isinstance(cust_a, dict) else None
            crew_obj = desc.get("crew_status")
            crew_status = crew_obj.get("orig") if isinstance(crew_obj, dict) else crew_obj
            etr = desc.get("etr")

            if lat is None or lng is None:
                logger.warning("Marker missing lat/lng — skipping: %s", marker.get("id"))
                continue

            fingerprint = make_fingerprint(start_time, cause, lat, lng)
            active_fingerprints.add(fingerprint)
            upsert_outage(
                conn,
                fingerprint=fingerprint,
                first_seen_snapshot_id=snapshot_id,
                start_time=start_time,
                cause=cause,
                lat=lat,
                lng=lng,
                last_seen_snapshot_id=snapshot_id,
            )
            insert_outage_snapshot(
                conn,
                snapshot_id=snapshot_id,
                fingerprint=fingerprint,
                cust_affected=cust_affected,
                crew_status=crew_status,
                etr=etr,
                raw_json=json.dumps(marker),
            )

        # Resolution detection: mark absent outages as resolved
        detect_resolutions(conn, snapshot_id, active_fingerprints)

        # Update snapshot markers_fetched count
        conn.execute(
            "UPDATE snapshots SET markers_fetched = ? WHERE id = ?",
            (markers_fetched, snapshot_id),
        )
        conn.commit()

        # ------------------------------------------------------------------
        # Step 7: Record success metrics
        # ------------------------------------------------------------------
        duration_ms = int((time.time() - start_epoch) * 1000)
        record_metrics(
            conn,
            poll_count=1,
            error_count=0,
            markers_fetched=markers_fetched,
            duration_ms=duration_ms,
        )

        # ------------------------------------------------------------------
        # End-of-cycle summary
        # ------------------------------------------------------------------
        failed_tile_count = 0  # fetch_all_tiles logs per-failure already
        if markers_fetched > 0:
            logger.info(
                "%d markers from %d tiles (%d failed)",
                markers_fetched,
                len(quadkeys),
                failed_tile_count,
            )
        else:
            logger.info(
                "0 active outages across %d tiles checked",
                len(quadkeys),
            )

    except BootstrapError:
        duration_ms = int((time.time() - start_epoch) * 1000)
        logger.critical("Bootstrap failed — halting scraper")
        try:
            record_metrics(
                conn,
                poll_count=1,
                error_count=1,
                markers_fetched=0,
                duration_ms=duration_ms,
            )
        except Exception as metric_err:
            logger.warning("Failed to record error metrics: %s", metric_err)
        raise  # propagate so main() can sys.exit(1)

    except Exception as exc:
        duration_ms = int((time.time() - start_epoch) * 1000)
        logger.error("Scraper failed: %s", exc, exc_info=True)
        try:
            record_metrics(
                conn,
                poll_count=1,
                error_count=1,
                markers_fetched=0,
                duration_ms=duration_ms,
            )
        except Exception as metric_err:
            logger.warning("Failed to record error metrics: %s", metric_err)
        raise

    finally:
        if owns_conn:
            conn.close()


def main() -> None:
    """Parse arguments, configure logging, and run one scrape cycle."""
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Hydro Ottawa outage scraper — single run"
    )
    parser.add_argument(
        "--db-path",
        default=os.environ.get("DB_PATH", "outages.db"),
        help="Path to SQLite database (default: $DB_PATH or outages.db)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG logging",
    )
    args = parser.parse_args()

    # Configure logging: stdout only, INFO by default, DEBUG if --verbose
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        stream=sys.stdout,
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    throttle_min = int(os.environ.get("THROTTLE_MIN_MS", "100"))
    throttle_max = int(os.environ.get("THROTTLE_MAX_MS", "500"))

    client = KubraClient(
        throttle_min_ms=throttle_min,
        throttle_max_ms=throttle_max,
    )

    try:
        run_once(db_path=args.db_path, client=client)
    except BootstrapError as exc:
        logger.critical("Bootstrap error: %s", exc)
        sys.exit(1)
    except Exception as exc:
        logger.error("Unexpected error: %s", exc)
        sys.exit(1)
    finally:
        client.close()


if __name__ == "__main__":
    main()
