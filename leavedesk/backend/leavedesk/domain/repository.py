from abc import ABC, abstractmethod
from datetime import date

from leavedesk.domain.cover import TeamCover
from leavedesk.domain.dates import overlaps
from leavedesk.domain.models import (
    Employee,
    Holiday,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Notification,
)
from leavedesk.domain.policies import LeaveBalance, all_policies

ACTIVE = (LeaveStatus.PENDING, LeaveStatus.APPROVED)


class LeaveRepository(ABC):
    """What LeaveService needs from the storage."""

    @abstractmethod
    def get_employee(self, employee_id: int) -> Employee | None: ...

    @abstractmethod
    def add_request(self, request: LeaveRequest) -> LeaveRequest: ...

    @abstractmethod
    def get_request(self, request_id: int) -> LeaveRequest | None: ...

    @abstractmethod
    def save_request(self, request: LeaveRequest) -> LeaveRequest: ...

    @abstractmethod
    def has_overlap(self, employee_id: int, start: date, end: date) -> bool: ...

    @abstractmethod
    def get_holidays(self, start: date, end: date) -> list[Holiday]: ...

    @abstractmethod
    def get_balance(
        self, employee_id: int, leave_type: LeaveType, year: int, for_update: bool = False
    ) -> LeaveBalance: ...

    @abstractmethod
    def save_balance(self, balance: LeaveBalance, request: LeaveRequest) -> None: ...

    @abstractmethod
    def get_cover(
        self, employee_id: int, start: date, end: date, for_update: bool = False
    ) -> TeamCover:
        """Approved leave of the others in the department. for_update: one approval at a time."""


class InMemoryRepository(LeaveRepository):
    """Used by the demo and the domain tests."""

    def __init__(self, employees: list[Employee]):
        self.employees = {employee.id: employee for employee in employees}
        self.requests: dict[int, LeaveRequest] = {}
        self.balances: dict[tuple, LeaveBalance] = {}
        self.notifications: list[Notification] = []
        self.holidays: list[Holiday] = []
        # department name -> people who must be at work
        self.min_present: dict[str, int] = {}

    def get_employee(self, employee_id):
        return self.employees.get(employee_id)

    def add_request(self, request):
        request.id = len(self.requests) + 1
        self.requests[request.id] = request.model_copy()
        return request

    def get_request(self, request_id):
        request = self.requests.get(request_id)
        return request.model_copy() if request else None

    def save_request(self, request):
        request.version += 1
        self.requests[request.id] = request.model_copy()
        return request

    def has_overlap(self, employee_id, start, end):
        for request in self.requests.values():
            if request.employee_id != employee_id or request.status not in ACTIVE:
                continue
            if overlaps(start, end, request.start_date, request.end_date):
                return True
        return False

    def get_holidays(self, start, end):
        return [holiday for holiday in self.holidays if start <= holiday.day <= end]

    def get_balance(self, employee_id, leave_type, year, for_update=False):
        key = (employee_id, leave_type, year)
        if key not in self.balances:
            entitled = all_policies()[leave_type].days_per_year
            self.balances[key] = LeaveBalance(employee_id, leave_type, year, entitled)
        return self.balances[key]

    def save_balance(self, balance, request):
        self.balances[(balance.employee_id, balance.leave_type, balance.year)] = balance

    def get_cover(self, employee_id, start, end, for_update=False):
        department = self.employees[employee_id].department
        members = [e.id for e in self.employees.values() if e.department == department]
        cover = TeamCover(department, len(members), self.min_present.get(department, 0))
        for request in self.requests.values():
            others = request.employee_id in members and request.employee_id != employee_id
            if others and request.status == LeaveStatus.APPROVED:
                cover.add_leave(request, start, end)
        return cover

    def add_notification(self, notification):
        notification = notification.model_copy()
        notification.id = len(self.notifications) + 1
        self.notifications.append(notification)
        return notification
