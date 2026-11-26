import asyncio
import logging
import time
from datetime import date
from decimal import Decimal

import pytest

from leavedesk import demo
from leavedesk.domain.dates import leave_days, overlaps, working_days
from leavedesk.domain.exceptions import (
    InsufficientBalanceError,
    InvalidLeaveRequestError,
    InvalidTransitionError,
    NotAllowedError,
    NotFoundError,
    OverlappingLeaveError,
    PolicyViolationError,
    StaleRequestError,
)
from leavedesk.domain.models import (
    DayPart,
    Employee,
    Event,
    Holiday,
    LeaveStatus,
    LeaveType,
    Manager,
)
from leavedesk.domain.notifications import EmailNotifier, InAppNotifier, Notifier, send_all
from leavedesk.domain.policies import LeaveBalance, LeavePolicy, all_policies
from leavedesk.domain.repository import InMemoryRepository
from leavedesk.domain.service import LeaveService

TODAY = date(2026, 6, 1)  # a Monday
ANNUAL, SICK, CASUAL = LeaveType.ANNUAL, LeaveType.SICK, LeaveType.CASUAL


@pytest.fixture
def sent():
    return []


@pytest.fixture
def repo():
    return InMemoryRepository(
        [
            Manager(id=1, name="Latha", email="latha@example.com"),
            Employee(id=2, name="Divya", email="divya@example.com", manager_id=1),
            Manager(id=3, name="Arun", email="arun@example.com"),
        ]
    )


@pytest.fixture
def service(repo, sent):
    return LeaveService(repo, all_policies(), sent.extend, today=lambda: TODAY)


def apply(service, start=date(2026, 6, 10), end=None, leave_type=ANNUAL, **kwargs):
    return service.apply(
        2, leave_type, start, end or start, kwargs.pop("reason", "Family"), **kwargs
    )


# dates


@pytest.mark.parametrize(
    "start, end, expected",
    [
        (date(2026, 6, 10), date(2026, 6, 10), 1),
        (date(2026, 6, 12), date(2026, 6, 15), 2),
        (date(2026, 6, 13), date(2026, 6, 14), 0),
        (date(2026, 6, 1), date(2026, 6, 14), 10),
    ],
)
def test_working_days_skip_weekends(start, end, expected):
    assert working_days(start, end, set()) == expected


def test_working_days_skip_holidays():
    holidays = {date(2026, 6, 11), date(2026, 6, 13)}
    assert working_days(date(2026, 6, 10), date(2026, 6, 15), holidays) == 3


def test_holiday_is_not_counted_as_leave(service, repo):
    repo.holidays = [Holiday(day=date(2026, 6, 11), name="Festival")]
    assert apply(service, date(2026, 6, 10), date(2026, 6, 12)).days == 2


@pytest.mark.parametrize("day_part", [DayPart.FULL, DayPart.MORNING])
def test_leave_only_on_a_holiday_is_refused(service, repo, day_part):
    repo.holidays = [Holiday(day=date(2026, 6, 10), name="Festival")]
    with pytest.raises(InvalidLeaveRequestError):
        apply(service, day_part=day_part)


def test_half_day_is_half():
    assert leave_days(date(2026, 6, 10), date(2026, 6, 10), True, set()) == Decimal("0.5")


def test_overlap_includes_the_last_day():
    assert overlaps(date(2026, 6, 10), date(2026, 6, 12), date(2026, 6, 12), date(2026, 6, 14))
    assert not overlaps(date(2026, 6, 10), date(2026, 6, 12), date(2026, 6, 13), date(2026, 6, 14))


# apply


def test_apply_creates_a_pending_request(service):
    request = apply(service, date(2026, 6, 10), date(2026, 6, 12))
    assert request.status == LeaveStatus.PENDING
    assert request.days == 3


@pytest.mark.parametrize(
    "start, end, extra",
    [
        (date(2026, 6, 12), date(2026, 6, 10), {}),
        (date(2026, 6, 13), date(2026, 6, 14), {}),
        (date(2026, 6, 10), date(2026, 6, 11), {"day_part": DayPart.MORNING}),
        (date(2026, 12, 30), date(2027, 1, 2), {}),
        (date(2026, 6, 10), date(2026, 6, 10), {"reason": "  hi  "}),
        (date(2026, 6, 10), date(2026, 6, 10), {"reason": "x" * 201}),
    ],
)
def test_invalid_requests_are_refused(service, repo, sent, start, end, extra):
    with pytest.raises(InvalidLeaveRequestError):
        apply(service, start, end, **extra)
    assert repo.requests == {}
    assert sent == []


def test_unknown_employee(service):
    with pytest.raises(NotFoundError):
        service.apply(99, ANNUAL, date(2026, 6, 10), date(2026, 6, 10), "Family")


def test_person_without_a_manager_cannot_apply(service):
    with pytest.raises(InvalidLeaveRequestError, match="no manager"):
        service.apply(1, ANNUAL, date(2026, 6, 10), date(2026, 6, 10), "Family")


def test_leave_can_be_requested_until_the_end_of_next_year(service):
    assert apply(service, date(2027, 12, 31)).days == 1
    with pytest.raises(InvalidLeaveRequestError, match="next year"):
        apply(service, date(2028, 1, 3))


def test_overlap_is_refused(service):
    apply(service, date(2026, 6, 10), date(2026, 6, 12))
    with pytest.raises(OverlappingLeaveError):
        apply(service, date(2026, 6, 12), date(2026, 6, 15))


def test_two_halves_of_a_day_overlap(service):
    apply(service, day_part=DayPart.MORNING)
    with pytest.raises(OverlappingLeaveError):
        apply(service, day_part=DayPart.AFTERNOON)


def test_dates_are_free_again_after_cancel(service):
    service.cancel(apply(service).id, 2)
    assert apply(service).status == LeaveStatus.PENDING


def test_not_enough_balance(service):
    with pytest.raises(InsufficientBalanceError):
        apply(service, date(2026, 9, 1), date(2026, 10, 16))


@pytest.mark.parametrize(
    "leave_type, start, end",
    [
        (ANNUAL, date(2026, 6, 5), date(2026, 6, 5)),
        (SICK, date(2026, 5, 28), date(2026, 5, 28)),
        (CASUAL, date(2026, 5, 29), date(2026, 5, 29)),
        (CASUAL, date(2026, 6, 9), date(2026, 6, 10)),
    ],
)
def test_policies_refuse(service, leave_type, start, end):
    with pytest.raises(PolicyViolationError):
        apply(service, start, end, leave_type)


@pytest.mark.parametrize(
    "leave_type, start",
    [(ANNUAL, date(2026, 6, 8)), (SICK, date(2026, 5, 29)), (CASUAL, TODAY)],
)
def test_policies_allow_the_limit(service, leave_type, start):
    assert apply(service, start, leave_type=leave_type).id == 1


def test_policy_is_abstract():
    with pytest.raises(TypeError):
        LeavePolicy()


# decide


def test_approve_uses_the_balance(service, repo):
    request = apply(service, date(2026, 6, 10), date(2026, 6, 12))
    assert service.approve(request.id, 1).status == LeaveStatus.APPROVED
    assert repo.get_balance(2, ANNUAL, 2026).remaining == 21


def test_second_approval_cannot_overspend(service, repo):
    repo.balances[(2, ANNUAL, 2026)] = LeaveBalance(2, ANNUAL, 2026, Decimal(2))
    first = apply(service, date(2026, 6, 10), date(2026, 6, 11))
    second = apply(service, date(2026, 6, 16), date(2026, 6, 16))
    service.approve(first.id, 1)
    with pytest.raises(InsufficientBalanceError):
        service.approve(second.id, 1)
    assert repo.get_request(second.id).status == LeaveStatus.PENDING


def test_reject_keeps_the_balance(service, repo):
    request = service.reject(apply(service).id, 1, "Release week")
    assert request.status == LeaveStatus.REJECTED
    assert request.decision_note == "Release week"
    assert repo.get_balance(2, ANNUAL, 2026).used == 0


def test_reject_needs_a_reason(service):
    with pytest.raises(InvalidLeaveRequestError):
        service.reject(apply(service).id, 1, "   ")


@pytest.mark.parametrize("person", [2, 3])
def test_only_own_manager_decides(service, person):
    request = apply(service)
    with pytest.raises(NotAllowedError):
        service.approve(request.id, person)
    with pytest.raises(NotAllowedError):
        service.reject(request.id, person, "No")


def test_only_owner_cancels(service):
    request = apply(service)
    with pytest.raises(NotAllowedError):
        service.cancel(request.id, 1)


def test_decided_request_cannot_change(service):
    request = apply(service)
    service.approve(request.id, 1)
    with pytest.raises(InvalidTransitionError):
        service.approve(request.id, 1)
    with pytest.raises(InvalidTransitionError):
        service.reject(request.id, 1, "Too late")
    with pytest.raises(InvalidTransitionError):
        service.cancel(request.id, 2)


def test_old_version_is_refused(service):
    with pytest.raises(StaleRequestError):
        service.approve(apply(service).id, 1, version=99)


# notifications


def test_who_is_notified(service, sent):
    request = apply(service)
    assert [(n.event, n.recipient_id) for n in sent] == [
        (Event.SUBMITTED, 2),
        (Event.SUBMITTED, 1),
    ]
    sent.clear()
    service.approve(request.id, 1)
    assert [(n.event, n.recipient_id) for n in sent] == [(Event.APPROVED, 2)]
    sent.clear()
    service.reject(apply(service, date(2026, 6, 17)).id, 1, "Release week")
    assert sent[-1].event == Event.REJECTED and sent[-1].recipient_id == 2
    sent.clear()
    service.cancel(apply(service, date(2026, 6, 18)).id, 2)
    assert [n.recipient_id for n in sent if n.event == Event.CANCELLED] == [2, 1]


def test_message_is_easy_to_read(service, sent):
    apply(service, date(2026, 6, 10), date(2026, 6, 12))
    assert sent[0].message == "Divya's annual leave (10 Jun 2026 to 12 Jun 2026) was submitted"
    apply(service, date(2026, 6, 17))
    assert "(17 Jun 2026)" in sent[-1].message


def test_notifications_are_sent_at_the_same_time(service, sent):
    class SlowNotifier(Notifier):
        async def send(self, notification):
            await asyncio.sleep(0.1)

    apply(service)
    start = time.perf_counter()
    asyncio.run(send_all([SlowNotifier()], sent * 5))
    assert time.perf_counter() - start < 0.5


def test_one_broken_notifier_does_not_stop_the_others(service, repo, sent):
    class BrokenNotifier(Notifier):
        async def send(self, notification):
            raise RuntimeError("mail server down")

    apply(service)
    asyncio.run(send_all([BrokenNotifier(), EmailNotifier(), InAppNotifier(repo)], sent))
    assert len(repo.notifications) == 2


# audit


def test_audit_logs_the_call_but_not_the_reason(service, caplog):
    caplog.set_level(logging.INFO, "leavedesk.audit")
    apply(service, reason="Fever and rest")
    assert "apply ok" in caplog.text
    assert "Fever" not in caplog.text


def test_audit_logs_failures(service, caplog):
    caplog.set_level(logging.INFO, "leavedesk.audit")
    with pytest.raises(NotFoundError):
        service.cancel(50, 2)
    assert "cancel failed: NotFoundError" in caplog.text


def test_demo_runs(capsys):
    demo.main()
    assert "Edge cases" in capsys.readouterr().out
