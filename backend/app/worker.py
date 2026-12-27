"""Sends waiting emails until it is stopped: python -m app.worker

The queue is the email_logs table, so no separate queue server is needed.
"""

import logging
import signal
import threading

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_engine
from app.services import emails

logger = logging.getLogger("bizledger")
PAUSE_SECONDS = 3


def run(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            with Session(get_engine(), expire_on_commit=False) as session:
                while not stop.is_set() and emails.send_next(session):
                    pass
        except SQLAlchemyError as exc:
            # The database may be restarting. Try again after the pause.
            logger.error("Email worker cannot use the database: %s", type(exc).__name__)
        stop.wait(PAUSE_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=get_settings().log_level, format="%(levelname)s %(message)s")
    stopping = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stopping.set())
    logger.info("Email worker started")
    run(stopping)
