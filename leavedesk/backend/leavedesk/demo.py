"""Run with: python -m leavedesk.demo (or run this file directly)"""

import logging
import sys
from datetime import date
from pathlib import Path

if not __package__:  # run as a file, so backend/ is not on the import path yet
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from leavedesk.domain.exceptions import (
    InsufficientBalanceError,
    InvalidLeaveRequestError,
    InvalidTransitionError,
    LeaveDeskError,
    OverlappingLeaveError,
)
from leavedesk.domain.models import DayPart, Employee, LeaveType, Manager
from leavedesk.domain.notifications import EmailNotifier, InAppNotifier
from leavedesk.domain.policies import all_policies
from leavedesk.domain.repository import InMemoryRepository
from leavedesk.domain.service import LeaveService, send_now

TODAY = date(2026, 6, 1)


def expect(title, error_class, func, *args):
    try:
        func(*args)
    except LeaveDeskError as exc:
        if not isinstance(exc, error_class):
            raise
        print(f"  {title}: {type(exc).__name__} - {exc}")
        return
    raise SystemExit(f"{title}: expected {error_class.__name__}")


def happy_path(service, repo):
    print("Happy path")
    request = service.apply(
        2, LeaveType.ANNUAL, date(2026, 6, 12), date(2026, 6, 15), "Family function"
    )
    print(f"  applied: Friday to Monday, {request.days} working days, {request.status.value}")
    request = service.approve(request.id, 1)
    balance = repo.get_balance(2, LeaveType.ANNUAL, 2026)
    print(f"  approved: {request.status.value}, {balance.remaining} days left")

    day = date(2026, 7, 1)
    other = service.apply(2, LeaveType.ANNUAL, day, day, "Bank work")
    other = service.reject(other.id, 1, "Release week")
    print(f"  rejected: {other.status.value}")

    day = date(2026, 7, 2)
    half = service.apply(2, LeaveType.CASUAL, day, day, "Dentist", DayPart.MORNING)
    half = service.cancel(half.id, 2)
    print(f"  half day: {half.days} days, {half.status.value}")


def edge_cases(service):
    print("Edge cases")

    def annual(start, end):
        service.apply(2, LeaveType.ANNUAL, start, end, "Edge case")

    def half_day(start, end):
        service.apply(2, LeaveType.CASUAL, start, end, "Edge case", DayPart.MORNING)

    bad = InvalidLeaveRequestError
    expect("end before start", bad, annual, date(2026, 8, 5), date(2026, 8, 3))
    expect("only a weekend", bad, annual, date(2026, 8, 8), date(2026, 8, 9))
    expect("overlap", OverlappingLeaveError, annual, date(2026, 6, 15), date(2026, 6, 16))
    expect("no balance", InsufficientBalanceError, annual, date(2026, 9, 1), date(2026, 10, 16))
    expect("half day over two dates", bad, half_day, date(2026, 8, 3), date(2026, 8, 4))
    # request 1 was approved in the happy path
    expect("approve twice", InvalidTransitionError, service.approve, 1, 1)


def main():
    logging.basicConfig(level=logging.WARNING, format="  log: %(message)s")
    logging.getLogger("leavedesk.audit").setLevel(logging.ERROR)

    latha = Manager(id=1, name="Latha Menon", email="latha@example.com", department="IT")
    divya = Employee(
        id=2, name="Divya Nair", email="divya@example.com", department="IT", manager_id=1
    )
    repo = InMemoryRepository([latha, divya])
    notify = send_now([EmailNotifier(), InAppNotifier(repo)])
    service = LeaveService(repo, all_policies(), notify, today=lambda: TODAY)

    happy_path(service, repo)
    edge_cases(service)

    print("Notifications")
    for item in repo.notifications:
        print(f"  to {repo.get_employee(item.recipient_id).name}: {item.message}")


if __name__ == "__main__":
    main()
