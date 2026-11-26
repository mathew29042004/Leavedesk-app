import asyncio
import logging
import threading
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from leavedesk.db import models as db
from leavedesk.domain.models import Notification
from leavedesk.domain.notifications import Notifier

logger = logging.getLogger("leavedesk.notifications")

MAX_ATTEMPTS = 4


class OutboxWorker:
    def __init__(self, sessions: sessionmaker, email: Notifier):
        self.sessions = sessions
        self.email = email
        self.stopping = threading.Event()
        self.thread = None

    def send(self, notifications: list[Notification]) -> None:
        """Background task after a request. The rows are already in the outbox."""
        self.send_waiting()

    def send_waiting(self) -> int:
        count = 0
        last_id = 0
        while True:
            last_id = self.send_next(last_id)
            if last_id is None:
                return count
            count += 1

    def send_next(self, after_id: int) -> int | None:
        with self.sessions.begin() as session:
            # SKIP LOCKED: another worker's row is left alone
            query = select(db.Outbox).where(db.Outbox.status == "NEW", db.Outbox.id > after_id)
            query = query.order_by(db.Outbox.id).limit(1).with_for_update(skip_locked=True)
            row = session.scalar(query)
            if row is None:
                return None
            row.attempts += 1
            try:
                asyncio.run(self.email.send(self._to_notification(row)))
            except Exception:
                logger.exception("could not send outbox row %s", row.id)
                if row.attempts >= MAX_ATTEMPTS:
                    row.status = "FAILED"
            else:
                notification = db.Notification(
                    tenant_id=row.tenant_id,
                    recipient_id=row.recipient_id,
                    event=row.event,
                    payload=row.payload,
                )
                session.add(notification)
                row.status = "SENT"
                row.sent_at = datetime.now(UTC)
            return row.id

    def _to_notification(self, row):
        return Notification(recipient_id=row.recipient_id, event=row.event, **row.payload)

    def start(self, seconds: float) -> None:
        self.thread = threading.Thread(target=self._run, args=(seconds,), daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stopping.set()
        self.thread.join()

    def _run(self, seconds):
        # picks up anything left behind, for example after a restart
        while not self.stopping.wait(seconds):
            try:
                self.send_waiting()
            except SQLAlchemyError:
                logger.exception("outbox check failed")
