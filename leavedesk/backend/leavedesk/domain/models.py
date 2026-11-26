from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class LeaveType(str, Enum):
    ANNUAL = "ANNUAL"
    SICK = "SICK"
    CASUAL = "CASUAL"


class LeaveStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class DayPart(str, Enum):
    FULL = "FULL"
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"


class Event(str, Enum):
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


def now() -> datetime:
    return datetime.now(UTC)


class Employee(BaseModel):
    id: int
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    department: str = ""
    manager_id: int | None = None

    @property
    def is_manager(self) -> bool:
        return False


class Manager(Employee):
    @property
    def is_manager(self) -> bool:
        return True


class LeaveRequest(BaseModel):
    id: int = 0
    employee_id: int
    leave_type: LeaveType
    start_date: date
    end_date: date
    day_part: DayPart = DayPart.FULL
    reason: str = Field(min_length=3, max_length=200)
    days: Decimal = Decimal(0)
    status: LeaveStatus = LeaveStatus.PENDING
    decided_by: int | None = None
    decision_note: str | None = None
    version: int = 1
    idempotency_key: str | None = None
    created_at: datetime = Field(default_factory=now)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end date is before start date")
        if self.start_date.year != self.end_date.year:
            raise ValueError("a request cannot go across two years")
        if self.day_part != DayPart.FULL and self.start_date != self.end_date:
            raise ValueError("a half day must be a single date")
        return self


class Notification(BaseModel):
    id: int = 0
    recipient_id: int
    event: Event
    message: str
    request_id: int
    read: bool = False
    created_at: datetime = Field(default_factory=now)


class Holiday(BaseModel):
    day: date
    name: str


class HistoryStep(BaseModel):
    """One line of a request's history, for example APPROVED by Latha Menon."""

    action: str
    actor_name: str
    at: datetime


class User(BaseModel):
    """A login account."""

    employee_id: int
    email: str
    password_hash: str
    failed_logins: int = 0
    locked_until: datetime | None = None
