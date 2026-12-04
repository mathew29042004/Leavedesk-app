import asyncio
from collections.abc import Callable
from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from leavedesk.domain.audit import audit
from leavedesk.domain.cover import day_amount
from leavedesk.domain.dates import leave_days, working_dates
from leavedesk.domain.exceptions import (
    InvalidLeaveRequestError,
    InvalidTransitionError,
    NotAllowedError,
    NotFoundError,
    OverlappingLeaveError,
    StaleRequestError,
)
from leavedesk.domain.models import (
    DayPart,
    Event,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Notification,
)
from leavedesk.domain.notifications import Notifier, build_notifications, send_all
from leavedesk.domain.policies import LeavePolicy
from leavedesk.domain.repository import LeaveRepository


class LeaveService:
    def __init__(
        self,
        repository: LeaveRepository,
        policies: dict[LeaveType, LeavePolicy],
        notify: Callable[[list[Notification]], None],
        today: Callable[[], date] = date.today,
    ):
        self.repository = repository
        self.policies = policies
        self.notify = notify
        self.today = today

    @audit
    def apply(
        self,
        employee_id: int,
        leave_type: LeaveType,
        start_date: date,
        end_date: date,
        reason: str,
        day_part: DayPart = DayPart.FULL,
        idempotency_key: str | None = None,
    ) -> LeaveRequest:
        employee = self._employee(employee_id)
        if employee.manager_id is None:
            raise InvalidLeaveRequestError("you have no manager to approve your leave")
        try:
            request = LeaveRequest(
                employee_id=employee_id,
                leave_type=leave_type,
                start_date=start_date,
                end_date=end_date,
                reason=reason,
                day_part=day_part,
                idempotency_key=idempotency_key,
            )
        except ValidationError as exc:
            message = exc.errors()[0]["msg"].removeprefix("Value error, ")
            raise InvalidLeaveRequestError(message) from exc

        if start_date.year > self.today().year + 1:
            raise InvalidLeaveRequestError("leave can be requested until the end of next year")

        request.days = self.count_days(start_date, end_date, request.day_part)
        if request.days == 0:
            raise InvalidLeaveRequestError("the dates contain no working days")

        self.policies[request.leave_type].validate(request, self.today())
        if self.repository.has_overlap(employee_id, start_date, end_date):
            raise OverlappingLeaveError("these dates overlap another request")
        balance = self.repository.get_balance(employee_id, request.leave_type, start_date.year)
        balance.check(request.days)

        request = self.repository.add_request(request)
        self.notify(build_notifications(Event.SUBMITTED, request, employee))
        return request

    def count_days(self, start_date: date, end_date: date, day_part: DayPart) -> Decimal:
        half_day = day_part != DayPart.FULL
        return leave_days(start_date, end_date, half_day, self._holidays(start_date, end_date))

    def short_days(
        self, employee_id: int, start_date: date, end_date: date, day_part: DayPart
    ) -> list[date]:
        """Days on which this leave would leave the department too short. Only a warning."""
        days = working_dates(start_date, end_date, self._holidays(start_date, end_date))
        cover = self.repository.get_cover(employee_id, start_date, end_date)
        return cover.short_days(days, day_amount(day_part))

    def _holidays(self, start_date, end_date):
        # a request stays in one year, so this never counts more than 366 dates
        if end_date < start_date or start_date.year != end_date.year:
            raise InvalidLeaveRequestError("the dates are not valid")
        return {holiday.day for holiday in self.repository.get_holidays(start_date, end_date)}

    @audit
    def approve(self, request_id: int, manager_id: int, version: int | None = None) -> LeaveRequest:
        request = self._request_to_decide(request_id, manager_id, version)
        # lock the department first, then the balance: always the same order, so no deadlock
        start, end = request.start_date, request.end_date
        cover = self.repository.get_cover(request.employee_id, start, end, for_update=True)
        cover.check(
            working_dates(start, end, self._holidays(start, end)), day_amount(request.day_part)
        )
        balance = self.repository.get_balance(
            request.employee_id, request.leave_type, request.start_date.year, for_update=True
        )
        balance.use(request.days)
        self.repository.save_balance(balance, request)
        return self._decide(request, LeaveStatus.APPROVED, Event.APPROVED, manager_id)

    @audit
    def reject(
        self, request_id: int, manager_id: int, note: str, version: int | None = None
    ) -> LeaveRequest:
        request = self._request_to_decide(request_id, manager_id, version)
        if not note.strip():
            raise InvalidLeaveRequestError("a reason is needed to reject")
        return self._decide(request, LeaveStatus.REJECTED, Event.REJECTED, manager_id, note.strip())

    @audit
    def cancel(self, request_id: int, employee_id: int) -> LeaveRequest:
        request = self._request(request_id)
        if request.employee_id != employee_id:
            raise NotAllowedError("you can only cancel your own request")
        self._check_pending(request)
        return self._decide(request, LeaveStatus.CANCELLED, Event.CANCELLED, employee_id)

    def _employee(self, employee_id):
        employee = self.repository.get_employee(employee_id)
        if employee is None:
            raise NotFoundError("employee not found")
        return employee

    def _request(self, request_id):
        request = self.repository.get_request(request_id)
        if request is None:
            raise NotFoundError("leave request not found")
        return request

    def _check_pending(self, request):
        if request.status != LeaveStatus.PENDING:
            raise InvalidTransitionError(f"the request is already {request.status.value.lower()}")

    def _request_to_decide(self, request_id, manager_id, version):
        request = self._request(request_id)
        employee = self._employee(request.employee_id)
        if employee.manager_id != manager_id:
            raise NotAllowedError("only the employee's manager can do this")
        self._check_pending(request)
        if version is not None and version != request.version:
            raise StaleRequestError()
        return request

    def _decide(self, request, status, event, person_id, note=None):
        request.status = status
        request.decided_by = person_id
        request.decision_note = note
        request = self.repository.save_request(request)
        employee = self._employee(request.employee_id)
        self.notify(build_notifications(event, request, employee))
        return request


def send_now(notifiers: list[Notifier]) -> Callable[[list[Notification]], None]:
    """Send straight away. Used by the demo, the API sends in the background."""

    def notify(notifications):
        asyncio.run(send_all(notifiers, notifications))

    return notify
