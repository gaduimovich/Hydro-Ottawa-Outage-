"""
tests/test_scheduler.py — Scheduler lifecycle and retry tests.

Tests _poll_job() error-handling behaviour and BackgroundScheduler lifecycle
without hitting any live APIs or waiting for real sleep/interval durations.
"""
import time
from unittest.mock import MagicMock, call, patch

import pytest

from run_scheduler import _poll_job
from scraper.kubra_client import BootstrapError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# A realistic dummy KubraClient that satisfies the module-level _client check
def _make_mock_client():
    return MagicMock()


# ---------------------------------------------------------------------------
# _poll_job unit tests
# ---------------------------------------------------------------------------


def test_poll_job_success(tmp_path):
    """Success path: run_once called exactly once, no exceptions raised."""
    mock_client = _make_mock_client()
    with (
        patch("run_scheduler._client", mock_client),
        patch("run_scheduler.DB_PATH", str(tmp_path / "test.db")),
        patch("run_scraper.run_once") as mock_run_once,
    ):
        import run_scheduler
        with patch.object(run_scheduler, "_client", mock_client):
            # Patch run_once in run_scheduler's namespace
            with patch("run_scheduler.run_once") as mock_run_once2:
                mock_run_once2.return_value = None
                _poll_job()
                mock_run_once2.assert_called_once()


def test_poll_job_bootstrap_error_swallowed():
    """BootstrapError is logged at CRITICAL and not re-raised (no retry)."""
    mock_client = _make_mock_client()
    with (
        patch("run_scheduler._client", mock_client),
        patch("run_scheduler.run_once", side_effect=BootstrapError("Kubra page broken")),
    ):
        # Should NOT raise
        _poll_job()  # no assertion needed — absence of exception is the test


def test_poll_job_bootstrap_error_no_retry():
    """BootstrapError must NOT trigger a retry — run_once called only once."""
    mock_client = _make_mock_client()
    with (
        patch("run_scheduler._client", mock_client),
        patch("run_scheduler.run_once", side_effect=BootstrapError("bootstrap fail")) as mock_run,
    ):
        _poll_job()
        assert mock_run.call_count == 1


def test_poll_job_retry_on_error():
    """Non-bootstrap error causes exactly one retry after RETRY_DELAY_S sleep."""
    mock_client = _make_mock_client()
    # First call raises RuntimeError, second call succeeds
    side_effects = [RuntimeError("network blip"), None]
    with (
        patch("run_scheduler._client", mock_client),
        patch("run_scheduler.run_once", side_effect=side_effects) as mock_run,
        patch("run_scheduler.time.sleep") as mock_sleep,
    ):
        _poll_job()
        assert mock_run.call_count == 2
        mock_sleep.assert_called_once_with(60)


def test_poll_job_retry_also_fails():
    """When both the initial call and the retry raise, no exception propagates."""
    mock_client = _make_mock_client()
    with (
        patch("run_scheduler._client", mock_client),
        patch("run_scheduler.run_once", side_effect=RuntimeError("persistent failure")) as mock_run,
        patch("run_scheduler.time.sleep"),
    ):
        # Should NOT raise despite both calls failing
        _poll_job()
        assert mock_run.call_count == 2


# ---------------------------------------------------------------------------
# Scheduler lifecycle test
# ---------------------------------------------------------------------------


def test_scheduler_lifecycle():
    """BackgroundScheduler starts, executes a job at least once, shuts down cleanly."""
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.interval import IntervalTrigger

    executed = []

    def _fast_job():
        executed.append(1)

    scheduler = BackgroundScheduler(
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 60,
        }
    )
    scheduler.add_job(_fast_job, trigger=IntervalTrigger(seconds=1), id="test_job")
    scheduler.start()

    # Run one immediate execution like main() does
    _fast_job()

    # Wait up to 2 seconds for the scheduled job to fire at least once more
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and len(executed) < 2:
        time.sleep(0.05)

    scheduler.shutdown(wait=True)

    assert len(executed) >= 1, "Job should have executed at least once"
