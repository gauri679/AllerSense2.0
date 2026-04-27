import os
import threading
import time

from app.services.api_data_service import fetch_and_store_environment_snapshot


_scheduler_thread = None
_scheduler_started = False


def _scheduler_loop(app, interval_seconds):
    with app.app_context():
        while True:
            fetch_and_store_environment_snapshot(fetch_reason="scheduler")
            time.sleep(interval_seconds)


def start_environment_scheduler(app):
    global _scheduler_thread, _scheduler_started

    if _scheduler_started or not app.config.get("SCHEDULER_ENABLED", True):
        return

    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return

    interval_minutes = max(1, int(app.config.get("SCHEDULER_FETCH_INTERVAL_MINUTES", 5)))
    interval_seconds = interval_minutes * 60

    _scheduler_thread = threading.Thread(
        target=_scheduler_loop,
        args=(app, interval_seconds),
        daemon=True,
        name="allersense-environment-scheduler",
    )
    _scheduler_thread.start()
    _scheduler_started = True
