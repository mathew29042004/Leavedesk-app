from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError

from leavedesk.db import models as db
from leavedesk.db.cursors import read_notification_cursor, read_request_cursor
from leavedesk.domain.cover import TeamCover
from leavedesk.domain.exceptions import OverlappingLeaveError, StaleRequestError
from leavedesk.domain.models import (
    Employee,
    HistoryStep,
    Holiday,
    LeaveRequest,
    Manager,
    Notification,
    User,
)
from leavedesk.domain.policies import LeaveBalance
from leavedesk.domain.repository import LeaveRepository


def to_employee(row: db.Employee) -> Employee:
    if row.is_manager:
        person_class = Manager
    else:
        person_class = Employee
    return person_class(
        id=row.id,
        name=row.name,
        email=row.email,
        department=row.department.name,
        manager_id=row.manager_id,
    )


def to_request(row: db.LeaveRequest) -> LeaveRequest:
    return LeaveRequest(
        id=row.id,
        employee_id=row.employee_id,
        leave_type=row.leave_type.code,
        start_date=row.start_date,
        end_date=row.end_date,
        day_part=row.day_part,
        reason=row.reason,
        days=row.days,
        status=row.status,
        decided_by=row.decided_by,
        decision_note=row.decision_note,
        idempotency_key=row.idempotency_key,
        version=row.version,
        created_at=row.created_at,
    )


def to_notification(row: db.Notification) -> Notification:
    return Notification(
        id=row.id,
        recipient_id=row.recipient_id,
        event=row.event,
        message=row.payload["message"],
        request_id=row.payload["request_id"],
        read=row.read_at is not None,
        created_at=row.created_at,
    )


class SqlRepository(LeaveRepository):
    def __init__(self, session: Session, tenant_id: int):
        self.session = session
        self.tenant_id = tenant_id

    def transaction(self):
        # end the read that loaded the signed-in user, then start a fresh transaction
        self.session.rollback()
        return self.session.begin()

    # employees and users

    def get_employee(self, employee_id):
        query = self._employees().where(db.Employee.id == employee_id)
        row = self.session.scalar(query)
        return to_employee(row) if row else None

    def get_team(self, manager_id):
        query = self._employees().where(db.Employee.manager_id == manager_id)
        return [to_employee(row) for row in self.session.scalars(query)]

    def search_employees(self, text, limit=20):
        # autoescape: % and _ in the text are ordinary letters
        query = self._employees().where(db.Employee.name.icontains(text, autoescape=True))
        query = query.order_by(db.Employee.name).limit(limit)
        return [to_employee(row) for row in self.session.scalars(query)]

    def get_user(self, email):
        query = select(db.User).where(
            db.User.tenant_id == self.tenant_id, db.User.email == email.lower()
        )
        row = self.session.scalar(query.with_for_update())
        if row is None:
            return None
        return User(
            employee_id=row.employee_id,
            email=row.email,
            password_hash=row.password_hash,
            failed_logins=row.failed_logins,
            locked_until=row.locked_until,
        )

    def save_user(self, user):
        row = self.session.scalar(select(db.User).where(db.User.employee_id == user.employee_id))
        row.failed_logins = user.failed_logins
        row.locked_until = user.locked_until

    # leave requests

    def add_request(self, request):
        row = db.LeaveRequest(
            tenant_id=self.tenant_id,
            employee_id=request.employee_id,
            leave_type_id=self._leave_type_row(request.leave_type).id,
            start_date=request.start_date,
            end_date=request.end_date,
            day_part=request.day_part.value,
            days=request.days,
            reason=request.reason,
            status=request.status.value,
            idempotency_key=request.idempotency_key,
        )
        self.session.add(row)
        try:
            self.session.flush()
        except IntegrityError as exc:
            # two requests at the same moment: the database refuses the second one
            if exc.orig.diag.constraint_name in (
                "ex_leave_requests_overlap",
                "uq_leave_requests_key",
            ):
                raise OverlappingLeaveError("these dates overlap another request") from exc
            raise
        self._audit(row, request.employee_id, "SUBMITTED")
        request.id = row.id
        return request

    def get_request(self, request_id):
        row = self.session.scalar(self._requests().where(db.LeaveRequest.id == request_id))
        return to_request(row) if row else None

    def save_request(self, request):
        row = self.session.get(db.LeaveRequest, request.id)
        if row.version != request.version:
            # someone else changed it after we read it
            raise StaleRequestError()
        row.status = request.status.value
        row.decided_by = request.decided_by
        row.decision_note = request.decision_note
        self._audit(row, request.decided_by, request.status.value)
        try:
            self.session.flush()
        except StaleDataError as exc:
            raise StaleRequestError() from exc
        request.version = row.version
        return request

    def has_overlap(self, employee_id, start, end):
        query = select(db.LeaveRequest.id).where(
            db.LeaveRequest.employee_id == employee_id,
            db.LeaveRequest.status.in_(["PENDING", "APPROVED"]),
            db.LeaveRequest.start_date <= end,
            db.LeaveRequest.end_date >= start,
        )
        return self.session.scalar(query.limit(1)) is not None

    def approved_between(self, employee_ids, start, end):
        query = self._requests().where(
            db.LeaveRequest.employee_id.in_(employee_ids),
            db.LeaveRequest.status == "APPROVED",
            db.LeaveRequest.start_date <= end,
            db.LeaveRequest.end_date >= start,
        )
        rows = self.session.scalars(query.order_by(db.LeaveRequest.start_date))
        return [to_request(row) for row in rows]

    def get_cover(self, employee_id, start, end, for_update=False):
        department_id = select(db.Employee.department_id).where(
            db.Employee.tenant_id == self.tenant_id, db.Employee.id == employee_id
        )
        query = select(db.Department).where(db.Department.id == department_id.scalar_subquery())
        if for_update:
            # a second approval in this department waits here until the first one commits,
            # then reads the leave again, so two approvals can never both take the last place
            query = query.with_for_update().execution_options(populate_existing=True)
        department = self.session.scalar(query)
        members = self.session.scalars(
            select(db.Employee.id).where(db.Employee.department_id == department.id)
        ).all()
        cover = TeamCover(department.name, len(members), department.min_present)
        # the employee's own leave is the one being checked, so only the others count
        others = [member for member in members if member != employee_id]
        for request in self.approved_between(others, start, end):
            cover.add_leave(request, start, end)
        return cover

    def get_history(self, request_id):
        query = (
            select(db.AuditLog, db.Employee.name)
            .join(db.Employee, db.Employee.id == db.AuditLog.actor_id)
            .where(db.AuditLog.tenant_id == self.tenant_id, db.AuditLog.request_id == request_id)
            .order_by(db.AuditLog.id)
        )
        steps = []
        for entry, name in self.session.execute(query):
            steps.append(HistoryStep(action=entry.action, actor_name=name, at=entry.created_at))
        return steps

    def find_by_key(self, employee_id, key):
        query = self._requests().where(
            db.LeaveRequest.employee_id == employee_id, db.LeaveRequest.idempotency_key == key
        )
        row = self.session.scalar(query)
        return to_request(row) if row else None

    def list_requests(self, employee_ids, status, newest_first, limit, cursor):
        position = tuple_(db.LeaveRequest.start_date, db.LeaveRequest.id)
        query = self._requests().where(db.LeaveRequest.employee_id.in_(employee_ids))
        if status is not None:
            query = query.where(db.LeaveRequest.status == status.value)
        if newest_first:
            if cursor:
                query = query.where(position < read_request_cursor(cursor))
            query = query.order_by(db.LeaveRequest.start_date.desc(), db.LeaveRequest.id.desc())
        else:
            if cursor:
                query = query.where(position > read_request_cursor(cursor))
            query = query.order_by(db.LeaveRequest.start_date, db.LeaveRequest.id)
        return [to_request(row) for row in self.session.scalars(query.limit(limit))]

    # holidays

    def get_holidays(self, start, end):
        query = select(db.Holiday).where(
            db.Holiday.tenant_id == self.tenant_id, db.Holiday.day.between(start, end)
        )
        rows = self.session.scalars(query.order_by(db.Holiday.day))
        return [Holiday(day=row.day, name=row.name) for row in rows]

    # balances

    def get_balance(self, employee_id, leave_type, year, for_update=False):
        type_row = self._leave_type_row(leave_type)
        if for_update:
            self._create_balance(employee_id, type_row, year)
        row = self._balance_row(employee_id, type_row.id, year, for_update)
        if row is None:
            return LeaveBalance(employee_id, leave_type, year, type_row.days_per_year)
        return LeaveBalance(employee_id, leave_type, year, row.entitled, row.used)

    def save_balance(self, balance, request):
        type_row = self._leave_type_row(balance.leave_type)
        row = self._balance_row(balance.employee_id, type_row.id, balance.year)
        row.used = balance.used
        movement = db.LeaveLedger(
            tenant_id=self.tenant_id,
            balance_id=row.id,
            request_id=request.id,
            change=-request.days,
            note="leave approved",
        )
        self.session.add(movement)

    def _balance_row(self, employee_id, leave_type_id, year, for_update=False):
        query = select(db.LeaveBalance).where(
            db.LeaveBalance.employee_id == employee_id,
            db.LeaveBalance.leave_type_id == leave_type_id,
            db.LeaveBalance.year == year,
        )
        if for_update:
            # populate_existing: read the row again after waiting for the lock
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.session.scalar(query)

    def _create_balance(self, employee_id, type_row, year):
        query = insert(db.LeaveBalance).values(
            tenant_id=self.tenant_id,
            employee_id=employee_id,
            leave_type_id=type_row.id,
            year=year,
            entitled=type_row.days_per_year,
            used=Decimal(0),
        )
        # nothing is added when the balance is already there
        query = query.on_conflict_do_nothing().returning(db.LeaveBalance.id)
        new_id = self.session.scalar(query)
        if new_id is not None:
            movement = db.LeaveLedger(
                tenant_id=self.tenant_id,
                balance_id=new_id,
                change=type_row.days_per_year,
                note="yearly entitlement",
            )
            self.session.add(movement)

    # notifications

    def add_to_outbox(self, notifications):
        for item in notifications:
            row = db.Outbox(
                tenant_id=self.tenant_id,
                recipient_id=item.recipient_id,
                event=item.event.value,
                payload={"message": item.message, "request_id": item.request_id},
            )
            self.session.add(row)

    def list_notifications(self, recipient_id, unread_only, limit, cursor):
        is_read = db.Notification.read_at.is_not(None)
        query = select(db.Notification).where(
            db.Notification.tenant_id == self.tenant_id,
            db.Notification.recipient_id == recipient_id,
        )
        if unread_only:
            query = query.where(db.Notification.read_at.is_(None))
        if cursor:
            read, last_id = read_notification_cursor(cursor)
            if read:
                query = query.where(is_read, db.Notification.id < last_id)
            else:
                query = query.where(or_(is_read, db.Notification.id < last_id))
        query = query.order_by(is_read, db.Notification.id.desc()).limit(limit)
        return [to_notification(row) for row in self.session.scalars(query)]

    def mark_read(self, notification_id, recipient_id):
        row = self.session.scalar(
            select(db.Notification).where(
                db.Notification.tenant_id == self.tenant_id,
                db.Notification.id == notification_id,
                db.Notification.recipient_id == recipient_id,
            )
        )
        if row is None:
            return None
        if row.read_at is None:
            row.read_at = datetime.now(UTC)
        return to_notification(row)

    def mark_all_read(self, recipient_id):
        result = self.session.execute(
            update(db.Notification)
            .where(
                db.Notification.tenant_id == self.tenant_id,
                db.Notification.recipient_id == recipient_id,
                db.Notification.read_at.is_(None),
            )
            .values(read_at=func.now())
        )
        return result.rowcount

    # helpers

    def _employees(self):
        return (
            select(db.Employee)
            .where(db.Employee.tenant_id == self.tenant_id)
            .options(selectinload(db.Employee.department))
        )

    def _requests(self):
        return (
            select(db.LeaveRequest)
            .where(db.LeaveRequest.tenant_id == self.tenant_id)
            .options(selectinload(db.LeaveRequest.leave_type))
        )

    def _leave_type_row(self, leave_type):
        query = select(db.LeaveType).where(
            db.LeaveType.tenant_id == self.tenant_id, db.LeaveType.code == leave_type.value
        )
        return self.session.scalars(query).one()

    def _audit(self, row, actor_id, action):
        entry = db.AuditLog(
            tenant_id=self.tenant_id, actor_id=actor_id, request_id=row.id, action=action
        )
        self.session.add(entry)
