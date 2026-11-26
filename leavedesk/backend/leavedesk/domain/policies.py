from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from leavedesk.domain.exceptions import InsufficientBalanceError, PolicyViolationError
from leavedesk.domain.models import LeaveRequest, LeaveType


@dataclass
class LeaveBalance:
    employee_id: int
    leave_type: LeaveType
    year: int
    entitled: Decimal
    used: Decimal = Decimal(0)

    @property
    def remaining(self) -> Decimal:
        return self.entitled - self.used

    def check(self, days: Decimal) -> None:
        if days > self.remaining:
            raise InsufficientBalanceError(
                f"{days} days requested but only {self.remaining} days left"
            )

    def use(self, days: Decimal) -> None:
        self.check(days)
        self.used += days


class LeavePolicy(ABC):
    leave_type: LeaveType
    days_per_year: Decimal

    @abstractmethod
    def validate(self, request: LeaveRequest, today: date) -> None:
        """Raise PolicyViolationError if the request breaks a rule."""


class AnnualLeavePolicy(LeavePolicy):
    leave_type = LeaveType.ANNUAL
    days_per_year = Decimal(24)
    notice_days = 7

    def validate(self, request: LeaveRequest, today: date) -> None:
        if request.start_date < today + timedelta(days=self.notice_days):
            raise PolicyViolationError(f"annual leave needs {self.notice_days} days' notice")


class SickLeavePolicy(LeavePolicy):
    leave_type = LeaveType.SICK
    days_per_year = Decimal(12)
    max_days_back = 3

    def validate(self, request: LeaveRequest, today: date) -> None:
        if request.start_date < today - timedelta(days=self.max_days_back):
            raise PolicyViolationError(
                f"sick leave can start at most {self.max_days_back} days in the past"
            )


class CasualLeavePolicy(LeavePolicy):
    leave_type = LeaveType.CASUAL
    days_per_year = Decimal(10)
    max_days = Decimal(1)

    def validate(self, request: LeaveRequest, today: date) -> None:
        if request.start_date < today:
            raise PolicyViolationError("casual leave cannot start in the past")
        if request.days > self.max_days:
            raise PolicyViolationError("casual leave is one day at a time")


def all_policies() -> dict[LeaveType, LeavePolicy]:
    policies = [AnnualLeavePolicy(), SickLeavePolicy(), CasualLeavePolicy()]
    return {policy.leave_type: policy for policy in policies}
