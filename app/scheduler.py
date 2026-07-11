"""
Background periodic integrity validator.

Uses APScheduler (AsyncIOScheduler) to re-run the full hash-chain check
across all storage nodes every INTEGRITY_CHECK_INTERVAL_SECONDS seconds.
Results are stored in module-level state and exposed via GET /logs/status.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import INTEGRITY_CHECK_INTERVAL_SECONDS
from app.registry import nodes_in_agreement, verify_all_nodes

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared state (populated by the scheduler)
# ---------------------------------------------------------------------------

last_check_timestamp: Optional[str] = None
last_check_passed: Optional[bool] = None

_scheduler: Optional[AsyncIOScheduler] = None


# ---------------------------------------------------------------------------
# Validator task
# ---------------------------------------------------------------------------

def _run_integrity_check() -> None:
    global last_check_timestamp, last_check_passed

    try:
        results = verify_all_nodes()
        all_valid = all(r.valid for r in results)
        agreement = nodes_in_agreement(results)
        passed = all_valid and agreement

        last_check_passed = passed
        last_check_timestamp = datetime.now(timezone.utc).isoformat()

        if passed:
            logger.info("Periodic integrity check PASSED – all nodes valid and in agreement.")
        else:
            logger.warning(
                "Periodic integrity check FAILED! Results: %s",
                [r.model_dump() for r in results],
            )
    except Exception:  # noqa: BLE001
        logger.exception("Error during periodic integrity check.")
        last_check_passed = False
        last_check_timestamp = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

def start_scheduler() -> None:
    global _scheduler
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _run_integrity_check,
        trigger="interval",
        seconds=INTEGRITY_CHECK_INTERVAL_SECONDS,
        id="integrity_check",
        replace_existing=True,
        next_run_time=datetime.now(timezone.utc),   # run immediately on startup
    )
    _scheduler.start()
    logger.info(
        "Integrity check scheduler started (interval=%ds).",
        INTEGRITY_CHECK_INTERVAL_SECONDS,
    )


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Integrity check scheduler stopped.")
