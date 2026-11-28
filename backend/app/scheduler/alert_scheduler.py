"""APScheduler background alert evaluation lifecycle."""

from __future__ import annotations

import atexit
import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask

from app.services.alert_service import evaluate_enabled_alerts

logger = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def _run_alert_check(app: Flask) -> None:
    with app.app_context():
        try:
            count = evaluate_enabled_alerts()
            logger.debug("Scheduled alert check finished (new_triggers=%s)", count)
        except Exception as exc:
            logger.error("Scheduled alert check failed: %s", exc)


def init_scheduler(app: Flask) -> None:
    """Start the background alert scheduler once when enabled for the process."""
    global _scheduler

    if not app.config.get("ENABLE_SCHEDULER", False) or app.config.get("TESTING", False):
        return

    # Avoid spawning duplicate schedulers in Flask's reloader parent process
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return

    if _scheduler is not None and _scheduler.running:
        return

    interval_seconds = max(30, int(app.config.get("ALERT_CHECK_INTERVAL", 300)))
    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        func=_run_alert_check,
        args=[app],
        trigger="interval",
        seconds=interval_seconds,
        id="weathergpt_alert_check",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.start()
    _scheduler = scheduler
    atexit.register(shutdown_scheduler)
    logger.info("Alert scheduler started (interval=%ss)", interval_seconds)


def shutdown_scheduler() -> None:
    """Shut down the background scheduler cleanly if running."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
