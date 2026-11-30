"""Purga periódica de eventos vencidos."""

import logging
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta

from backend.events.repository import delete_events_before

logger = logging.getLogger(__name__)


def _purge_expired_events(app) -> None:
    cutoff = datetime.now(UTC) - timedelta(days=app.config["EVENT_RETENTION_DAYS"])
    deleted_count = delete_events_before(cutoff)
    if deleted_count:
        logger.info("Se eliminaron %d eventos vencidos.", deleted_count)


def _run_periodically(app) -> None:
    while True:
        time.sleep(app.config["EVENT_RETENTION_CHECK_INTERVAL_SECONDS"])
        try:
            with app.app_context():
                _purge_expired_events(app)
        except sqlite3.Error:
            logger.exception(
                "No se pudieron eliminar eventos vencidos; se reintentará "
                "en el siguiente ciclo."
            )


def start_retention_worker(app) -> None:
    try:
        with app.app_context():
            _purge_expired_events(app)
    except sqlite3.Error:
        logger.exception("No se pudo completar la purga inicial de eventos.")
        raise

    threading.Thread(
        target=_run_periodically,
        args=(app,),
        daemon=True,
        name="event-retention-worker",
    ).start()
