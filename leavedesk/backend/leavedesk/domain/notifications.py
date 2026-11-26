import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import date

from leavedesk.domain.models import Employee, Event, LeaveRequest, Notification

logger = logging.getLogger("leavedesk.notifications")

NOTIFY_MANAGER = {Event.SUBMITTED, Event.CANCELLED}


class Notifier(ABC):
    @abstractmethod
    async def send(self, notification: Notification) -> None: ...


class EmailNotifier(Notifier):
    """Stub. A real version would call a mail server here."""

    async def send(self, notification: Notification) -> None:
        await asyncio.sleep(0.01)
        logger.info("email to employee %s: %s", notification.recipient_id, notification.event.value)


class InAppNotifier(Notifier):
    def __init__(self, repository):
        self.repository = repository

    async def send(self, notification: Notification) -> None:
        self.repository.add_notification(notification)


async def send_all(notifiers: list[Notifier], notifications: list[Notification]) -> None:
    jobs = []
    for notification in notifications:
        for notifier in notifiers:
            jobs.append(notifier.send(notification))
    results = await asyncio.gather(*jobs, return_exceptions=True)
    # one failed email should not stop the others
    for result in results:
        if isinstance(result, Exception):
            logger.error("notification failed: %s", result)


def show_date(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def build_notifications(
    event: Event, request: LeaveRequest, employee: Employee
) -> list[Notification]:
    if request.start_date == request.end_date:
        dates = show_date(request.start_date)
    else:
        dates = f"{show_date(request.start_date)} to {show_date(request.end_date)}"
    message = (
        f"{employee.name}'s {request.leave_type.value.lower()} leave "
        f"({dates}) was {event.value.lower()}"
    )
    recipients = [employee.id]
    if event in NOTIFY_MANAGER and employee.manager_id is not None:
        recipients.append(employee.manager_id)
    notifications = []
    for person in recipients:
        notifications.append(
            Notification(recipient_id=person, event=event, message=message, request_id=request.id)
        )
    return notifications
