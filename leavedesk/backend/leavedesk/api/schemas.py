from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from leavedesk.domain.models import (
    DayPart,
    Employee,
    Event,
    Holiday,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
)
from leavedesk.domain.policies import LeaveBalance


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str

    @classmethod
    def build(cls, employee: Employee):
        role = "MANAGER" if employee.is_manager else "EMPLOYEE"
        return cls(id=employee.id, name=employee.name, email=employee.email, role=role)


class EmployeeOut(BaseModel):
    id: int
    name: str
    department: str


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class BalanceOut(BaseModel):
    leave_type: LeaveType
    year: int
    entitled: float
    used: float
    remaining: float

    @classmethod
    def build(cls, balance: LeaveBalance):
        return cls(
            leave_type=balance.leave_type,
            year=balance.year,
            entitled=balance.entitled,
            used=balance.used,
            remaining=balance.remaining,
        )


class LeaveIn(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    day_part: DayPart = DayPart.FULL
    reason: str = Field(min_length=3, max_length=200)


class DaysOut(BaseModel):
    days: float


class CoverOut(BaseModel):
    short_days: list[date]


class ClashOut(BaseModel):
    employee_name: str
    start_date: date
    end_date: date


class TeamLeaveOut(BaseModel):
    employee_name: str
    start_date: date
    end_date: date
    day_part: DayPart


class TeamCalendarOut(BaseModel):
    holidays: list[Holiday]
    leave: list[TeamLeaveOut]


class ApproveIn(BaseModel):
    version: int | None = None


class RejectIn(BaseModel):
    reason: str = Field(min_length=1, max_length=200)
    version: int | None = None

    @field_validator("reason")
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError("a reason is needed to reject")
        return value


class LeaveOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    leave_type: LeaveType
    start_date: date
    end_date: date
    day_part: DayPart
    days: float
    reason: str
    status: LeaveStatus
    decided_by: int | None
    decision_note: str | None
    version: int
    created_at: datetime

    @classmethod
    def build(cls, request: LeaveRequest, employee_name: str):
        return cls(**request.model_dump(), employee_name=employee_name)


class LeavePage(BaseModel):
    items: list[LeaveOut]
    next_cursor: str | None


class NotificationOut(BaseModel):
    id: int
    event: Event
    message: str
    request_id: int
    read: bool
    created_at: datetime


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    next_cursor: str | None


class CountOut(BaseModel):
    count: int
