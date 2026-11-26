"""A cursor is the position of the last row on a page, written as text."""

from datetime import date

from leavedesk.domain.exceptions import BadRequestError
from leavedesk.domain.models import LeaveRequest, Notification


def request_cursor(request: LeaveRequest) -> str:
    return f"{request.start_date}_{request.id}"


def read_request_cursor(cursor: str) -> tuple[date, int]:
    try:
        day, request_id = cursor.split("_")
        return date.fromisoformat(day), int(request_id)
    except ValueError as exc:
        raise BadRequestError("the cursor is not valid") from exc


def notification_cursor(notification: Notification) -> str:
    return f"{int(notification.read)}_{notification.id}"


def read_notification_cursor(cursor: str) -> tuple[bool, int]:
    try:
        read, notification_id = cursor.split("_")
        return bool(int(read)), int(notification_id)
    except ValueError as exc:
        raise BadRequestError("the cursor is not valid") from exc
