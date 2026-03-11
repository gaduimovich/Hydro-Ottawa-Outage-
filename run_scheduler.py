"""
run_scheduler.py — Continuous polling entrypoint for Hydro Ottawa outage scraper.

Wraps run_once() (single-shot mode in run_scraper.py) with APScheduler-based
15-minute interval polling, retry-once logic on transient failures, and
graceful SIGINT/SIGTERM shutdown.

Usage:
    uv run python run_scheduler.py [--db-path PATH] [--verbose] [--interval MINUTES]
"""
import argparse
import logging
import os
import signal
import sys
import threading
import time

from dotenv import load_dotenv

from run_scraper import run_once
from scraper.kubra_client import BootstrapError, KubraClient

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)

POLL_INTERVAL_MIN = 15
RETRY_DELAY_S = 60
DB_PATH = os.environ.get("DB_PATH", "outages.db")

# Module-level KubraClient instance — created once and reused across polls.
# Will be overridden in main() after loading env and args.
_client: KubraClient | None = None


def _poll_job() -> None:
    """Execute one scrape cycle.

    Catches all exceptions so the scheduler remains alive:
    - BootstrapError: logged at CRITICAL, no retry (bootstrap issues require
      human intervention — retrying immediately won't help).
    - Other exceptions: retried once after RETRY_DELAY_S seconds. If the
      retry also fails, the error is logged and swallowed.
    """
    global _client
    if _client is None:
        logger.error("_poll_job called before _client was initialised")
        return

    try:
        run_once(db_path=DB_PATH, client=_client)
    except BootstrapError as exc:
        logger.critical("Bootstrap failed in scheduled poll: %s", exc)
        # No retry — BootstrapError indicates a structural issue with the
        # Kubra page that won't resolve itself within 60 seconds.
    except Exception as exc:
        logger.error("Poll failed, retrying in %ds: %s", RETRY_DELAY_S, exc, exc_info=True)
        time.sleep(RETRY_DELAY_S)
        try:
            run_once(db_path=DB_PATH, client=_client)
        except Exception as retry_exc:
            logger.error("Retry also failed — waiting for next cycle: %s", retry_exc, exc_info=True)


def main() -> None:
    """Configure logging, create scheduler, run continuous polling."""
    global _client, DB_PATH

    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Hydro Ottawa outage scheduler — continuous polling"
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
    parser.add_argument(
        "--interval",
        type=int,
        default=POLL_INTERVAL_MIN,
        help=f"Poll interval in minutes (default: {POLL_INTERVAL_MIN})",
    )
    args = parser.parse_args()

    # Update module-level DB_PATH based on resolved argument
    DB_PATH = args.db_path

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

    _client = KubraClient(
        throttle_min_ms=throttle_min,
        throttle_max_ms=throttle_max,
    )

    # Graceful shutdown event — set by SIGINT/SIGTERM handlers
    shutdown_event = threading.Event()

    def _handle_signal(signum, frame):
        sig_name = signal.Signals(signum).name
        logger.info("Received %s — initiating graceful shutdown", sig_name)
        shutdown_event.set()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    scheduler = BackgroundScheduler(
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 60,
        }
    )
    scheduler.add_job(
        _poll_job,
        trigger=IntervalTrigger(minutes=args.interval),
        id="poll_job",
    )

    logger.info(
        "Starting scheduler — polling every %d minute(s), db=%s",
        args.interval,
        DB_PATH,
    )
    scheduler.start()

    # Run immediately so first data arrives without waiting a full interval
    logger.info("Running initial poll immediately")
    _poll_job()

    # Block until shutdown signal received
    shutdown_event.wait()

    logger.info("Shutting down scheduler (waiting for running job to finish)")
    scheduler.shutdown(wait=True)
    _client.close()
    logger.info("Scheduler stopped — goodbye")


if __name__ == "__main__":
    main()
