from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Days = Numeric(5, 1)
Timestamp = DateTime(timezone=True)


class Base(DeclarativeBase):
    pass


def primary_key():
    return mapped_column(BigInteger, Identity(), primary_key=True)


def foreign_key(target, index=True, nullable=False):
    return mapped_column(BigInteger, ForeignKey(target), index=index, nullable=nullable)


def created():
    return mapped_column(Timestamp, server_default=func.now())


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[int] = primary_key()
    name: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created()


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name"),
        CheckConstraint("min_present >= 0", name="ck_departments_min_present"),
    )
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id", index=False)
    name: Mapped[str] = mapped_column(Text)
    # people who must be at work on every working day
    min_present: Mapped[int] = mapped_column(server_default=text("0"))


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email"),
        Index(
            "ix_employees_name",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id", index=False)
    department_id: Mapped[int] = foreign_key("departments.id")
    manager_id: Mapped[int | None] = foreign_key("employees.id", nullable=True)
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    is_manager: Mapped[bool] = mapped_column(server_default=text("false"))
    department: Mapped[Department] = relationship(lazy="raise")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email"),)
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id", index=False)
    employee_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("employees.id"), unique=True)
    email: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    failed_logins: Mapped[int] = mapped_column(server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(Timestamp)


class LeaveType(Base):
    __tablename__ = "leave_types"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id", index=False)
    code: Mapped[str] = mapped_column(Text)
    days_per_year: Mapped[Decimal] = mapped_column(Days)


class Holiday(Base):
    __tablename__ = "holidays"
    __table_args__ = (UniqueConstraint("tenant_id", "day"),)
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id", index=False)
    day: Mapped[date]
    name: Mapped[str] = mapped_column(Text)


class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_leave_requests_dates"),
        CheckConstraint("days > 0", name="ck_leave_requests_days"),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="ck_leave_requests_status",
        ),
        CheckConstraint(
            "day_part IN ('FULL', 'MORNING', 'AFTERNOON')", name="ck_leave_requests_day_part"
        ),
        CheckConstraint("length(reason) BETWEEN 3 AND 200", name="ck_leave_requests_reason"),
        Index(
            "uq_leave_requests_key",
            "employee_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index(
            "ix_leave_requests_pending",
            "employee_id",
            "start_date",
            "id",
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("ix_leave_requests_history", "employee_id", text("start_date DESC"), text("id DESC")),
    )
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id")
    employee_id: Mapped[int] = foreign_key("employees.id", index=False)
    leave_type_id: Mapped[int] = foreign_key("leave_types.id")
    start_date: Mapped[date]
    end_date: Mapped[date]
    day_part: Mapped[str] = mapped_column(Text)
    days: Mapped[Decimal] = mapped_column(Days)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    decided_by: Mapped[int | None] = foreign_key("employees.id", nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = created()
    leave_type: Mapped[LeaveType] = relationship(lazy="raise")

    __mapper_args__ = {"version_id_col": version}


class LeaveBalance(Base):
    __tablename__ = "leave_balances"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balances"),
        CheckConstraint("used >= 0 AND used <= entitled", name="ck_leave_balances_used"),
    )
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id")
    employee_id: Mapped[int] = foreign_key("employees.id", index=False)
    leave_type_id: Mapped[int] = foreign_key("leave_types.id")
    year: Mapped[int]
    entitled: Mapped[Decimal] = mapped_column(Days)
    used: Mapped[Decimal] = mapped_column(Days)


class LeaveLedger(Base):
    """Append only. Sum of change = entitled - used of the balance."""

    __tablename__ = "leave_ledger"
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id")
    balance_id: Mapped[int] = foreign_key("leave_balances.id")
    request_id: Mapped[int | None] = foreign_key("leave_requests.id", nullable=True)
    change: Mapped[Decimal] = mapped_column(Days)
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id")
    actor_id: Mapped[int | None] = foreign_key("employees.id", nullable=True)
    request_id: Mapped[int | None] = foreign_key("leave_requests.id", nullable=True)
    action: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_unread",
            "recipient_id",
            "id",
            postgresql_where=text("read_at IS NULL"),
        ),
    )
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id")
    recipient_id: Mapped[int] = foreign_key("employees.id")
    event: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONB)
    read_at: Mapped[datetime | None] = mapped_column(Timestamp)
    created_at: Mapped[datetime] = created()


class Outbox(Base):
    __tablename__ = "notification_outbox"
    __table_args__ = (
        CheckConstraint("status IN ('NEW', 'SENT', 'FAILED')", name="ck_outbox_status"),
        Index("ix_outbox_new", "id", postgresql_where=text("status = 'NEW'")),
    )
    id: Mapped[int] = primary_key()
    tenant_id: Mapped[int] = foreign_key("tenants.id")
    recipient_id: Mapped[int] = foreign_key("employees.id")
    event: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, server_default="NEW")
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    created_at: Mapped[datetime] = created()
    sent_at: Mapped[datetime | None] = mapped_column(Timestamp)
