import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import DatabaseError, DBAPIError, IntegrityError, OperationalError

from leavedesk.api.stream import Broker
from leavedesk.db import models as db
from leavedesk.db.listener import Listener
from leavedesk.db.outbox import MAX_ATTEMPTS, OutboxWorker
from leavedesk.db.repository import SqlRepository
from leavedesk.domain.exceptions import (
    InsufficientBalanceError,
    LeaveDeskError,
    OverlappingLeaveError,
    StaleRequestError,
    TeamTooShortError,
)
from leavedesk.domain.models import LeaveType
from leavedesk.domain.notifications import EmailNotifier, Notifier
from leavedesk.domain.policies import all_policies
from leavedesk.domain.service import LeaveService

LATHA, ARUN, DIVYA, JOEL = 1, 2, 3, 4
ANNUAL = LeaveType.ANNUAL


def make_service(session, tenant_id):
    repo = SqlRepository(session, tenant_id)
    return LeaveService(repo, all_policies(), repo.add_to_outbox, lambda: date(2026, 6, 1))


def apply(sessions, tenant_id, start, end=None, employee_id=DIVYA):
    with sessions.begin() as session:
        service = make_service(session, tenant_id)
        return service.apply(employee_id, ANNUAL, start, end or start, "Family function").id


def add_row(sessions, tenant_id, **changes):
    values = {
        "tenant_id": tenant_id,
        "employee_id": DIVYA,
        "leave_type_id": 1,
        "start_date": date(2026, 6, 10),
        "end_date": date(2026, 6, 12),
        "day_part": "FULL",
        "days": 3,
        "reason": "Family function",
        "status": "PENDING",
    }
    values.update(changes)
    with sessions.begin() as session:
        session.add(db.LeaveRequest(**values))


def count(sessions, table):
    with sessions() as session:
        return session.scalar(select(func.count()).select_from(table))


# constraints


def test_database_refuses_overlap(sessions, tenant_id):
    add_row(sessions, tenant_id)
    with pytest.raises(IntegrityError, match="ex_leave_requests_overlap"):
        add_row(sessions, tenant_id, start_date=date(2026, 6, 12), end_date=date(2026, 6, 15))
    add_row(sessions, tenant_id, status="REJECTED")
    add_row(sessions, tenant_id, employee_id=ARUN)
    add_row(sessions, tenant_id, start_date=date(2026, 6, 13), end_date=date(2026, 6, 15))


@pytest.mark.parametrize(
    "changes, constraint",
    [
        ({"end_date": date(2026, 6, 9)}, "leave_requests"),
        ({"days": 0}, "ck_leave_requests_days"),
        ({"status": "MAYBE"}, "ck_leave_requests_status"),
        ({"reason": "hi"}, "ck_leave_requests_reason"),
        ({"reason": None}, "reason"),
        ({"employee_id": 999}, "employee_id_fkey"),
    ],
)
def test_database_refuses_bad_rows(sessions, tenant_id, changes, constraint):
    with pytest.raises(DBAPIError) as error:
        add_row(sessions, tenant_id, **changes)
    assert constraint in str(error.value) or "range lower bound" in str(error.value)


def test_email_is_unique_in_a_tenant(sessions, tenant_id):
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.add(
            db.Employee(
                tenant_id=tenant_id, department_id=1, name="Other", email="divya@example.com"
            )
        )


def test_every_foreign_key_has_an_index(sessions, tenant_id):
    query = text("""
        SELECT c.conrelid::regclass || '.' || a.attname
        FROM pg_constraint c
        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
        WHERE c.contype = 'f' AND NOT EXISTS (
            SELECT 1 FROM pg_index i
            WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1] AND i.indpred IS NULL)
    """)
    with sessions() as session:
        assert session.scalars(query).all() == []


# approvals


def test_balance_equals_the_ledger(sessions, tenant_id):
    request_id = apply(sessions, tenant_id, date(2026, 6, 10), date(2026, 6, 11))
    with sessions.begin() as session:
        make_service(session, tenant_id).approve(request_id, LATHA)
    with sessions() as session:
        balance = session.scalars(select(db.LeaveBalance)).one()
        total = session.scalar(select(func.sum(db.LeaveLedger.change)))
        assert total == balance.entitled - balance.used == Decimal(22)
        actions = session.scalars(select(db.AuditLog.action).order_by(db.AuditLog.id)).all()
        assert actions == ["SUBMITTED", "APPROVED"]


def approve_together(sessions, tenant_id, request_ids):
    """Both threads read their request first, then approve at the same time."""
    barrier = threading.Barrier(len(request_ids))

    def approve(request_id):
        try:
            with sessions.begin() as session:
                repo = SqlRepository(session, tenant_id)
                read = repo.get_request

                def read_then_wait(wanted_id):
                    request = read(wanted_id)
                    barrier.wait(timeout=5)
                    return request

                repo.get_request = read_then_wait
                service = LeaveService(repo, all_policies(), repo.add_to_outbox)
                service.approve(request_id, LATHA)
            return "approved"
        except LeaveDeskError as exc:
            return type(exc)

    with ThreadPoolExecutor(len(request_ids)) as pool:
        return list(pool.map(approve, request_ids))


def test_parallel_approvals_cannot_overspend(sessions, tenant_id):
    first = apply(sessions, tenant_id, date(2026, 6, 10), date(2026, 6, 11))
    second = apply(sessions, tenant_id, date(2026, 6, 16), date(2026, 6, 17))
    with sessions.begin() as session:
        repo = SqlRepository(session, tenant_id)
        repo.get_balance(DIVYA, ANNUAL, 2026, for_update=True)
        session.execute(text("UPDATE leave_balances SET entitled = 3"))

    results = approve_together(sessions, tenant_id, [first, second])
    assert set(results) == {"approved", InsufficientBalanceError}
    with sessions() as session:
        assert session.scalar(select(db.LeaveBalance.used)) == 2
        deductions = select(func.count()).where(db.LeaveLedger.change < 0)
        assert session.scalar(deductions) == 1


def test_same_request_approved_twice_at_once(sessions, tenant_id):
    request_id = apply(sessions, tenant_id, date(2026, 6, 10))
    results = approve_together(sessions, tenant_id, [request_id, request_id])
    assert set(results) == {"approved", StaleRequestError}
    with sessions() as session:
        assert session.scalar(select(db.LeaveBalance.used)) == 1


def test_parallel_approvals_keep_the_team_cover(sessions, tenant_id):
    # Engineering has 3 people and needs 2 at work: only one of the two may be away
    divya = apply(sessions, tenant_id, date(2026, 6, 10))
    joel = apply(sessions, tenant_id, date(2026, 6, 10), employee_id=JOEL)
    results = approve_together(sessions, tenant_id, [divya, joel])
    assert sorted(results, key=str) == sorted(["approved", TeamTooShortError], key=str)
    with sessions() as session:
        approved = select(func.count()).where(db.LeaveRequest.status == "APPROVED")
        assert session.scalar(approved) == 1


def test_parallel_apply_for_the_same_dates(sessions, tenant_id):
    def try_apply(_):
        try:
            return apply(sessions, tenant_id, date(2026, 6, 10))
        except (OverlappingLeaveError, OperationalError) as exc:
            return type(exc)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(try_apply, range(4)))
    assert len([r for r in results if isinstance(r, int)]) == 1
    assert count(sessions, db.LeaveRequest) == 1


def test_list_does_not_do_n_plus_1_queries(sessions, tenant_id, app_engine):
    for day in (8, 9, 10, 11, 12):
        apply(sessions, tenant_id, date(2026, 6, day))
    queries = []

    def remember(conn, cursor, statement, *args):
        queries.append(statement)

    event.listen(app_engine, "before_cursor_execute", remember)
    try:
        with sessions() as session:
            repo = SqlRepository(session, tenant_id)
            assert len(repo.list_requests([DIVYA], None, True, 20, None)) == 5
    finally:
        event.remove(app_engine, "before_cursor_execute", remember)
    assert len(queries) == 2


# outbox


def test_rolled_back_approval_leaves_no_notification(sessions, tenant_id):
    request_id = apply(sessions, tenant_id, date(2026, 6, 10))
    worker = OutboxWorker(sessions, EmailNotifier())
    worker.send_waiting()
    before = count(sessions, db.Notification)

    with pytest.raises(RuntimeError), sessions.begin() as session:
        make_service(session, tenant_id).approve(request_id, LATHA)
        session.flush()
        raise RuntimeError("something broke before commit")

    assert worker.send_waiting() == 0
    assert count(sessions, db.Notification) == before
    with sessions() as session:
        assert session.get(db.LeaveRequest, request_id).status == "PENDING"


def test_two_workers_never_send_the_same_row(sessions, tenant_id):
    for day in (8, 9, 10, 11, 12):
        apply(sessions, tenant_id, date(2026, 6, day))
    workers = [OutboxWorker(sessions, EmailNotifier()) for _ in range(2)]
    with ThreadPoolExecutor(2) as pool:
        sent = list(pool.map(lambda worker: worker.send_waiting(), workers))
    assert sum(sent) == 10
    assert count(sessions, db.Notification) == 10


def test_locked_row_is_skipped(sessions, tenant_id):
    apply(sessions, tenant_id, date(2026, 6, 10))
    with sessions.begin() as session:
        session.scalar(select(db.Outbox).order_by(db.Outbox.id).limit(1).with_for_update())
        assert OutboxWorker(sessions, EmailNotifier()).send_waiting() == 1


def test_failed_email_is_tried_again_then_given_up(sessions, tenant_id):
    class BrokenEmail(Notifier):
        async def send(self, notification):
            raise RuntimeError("mail server down")

    apply(sessions, tenant_id, date(2026, 6, 10))
    worker = OutboxWorker(sessions, BrokenEmail())
    for _ in range(MAX_ATTEMPTS):
        worker.send_waiting()
    with sessions() as session:
        assert set(session.scalars(select(db.Outbox.status))) == {"FAILED"}
    assert count(sessions, db.Notification) == 0


def test_new_notification_reaches_the_stream(sessions, tenant_id, urls):
    async def run():
        broker = Broker()
        queue = broker.subscribe(LATHA)
        listener = Listener(urls[0], broker)
        listener.start(asyncio.get_running_loop())
        await asyncio.sleep(0.5)

        def submit():
            apply(sessions, tenant_id, date(2026, 6, 10))
            OutboxWorker(sessions, EmailNotifier()).send_waiting()

        await asyncio.to_thread(submit)
        data = await asyncio.wait_for(queue.get(), 5)
        await asyncio.to_thread(listener.stop)
        return data

    data = asyncio.run(run())
    assert data["event"] == "SUBMITTED"
    assert "Divya Nair" in data["message"]
    assert "recipient_id" not in data


# security


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE extra (id int)",
        "DROP TABLE leave_requests",
        "ALTER TABLE leave_requests ADD COLUMN extra int",
        "DELETE FROM leave_requests",
        "UPDATE leave_ledger SET change = 100",
        "DELETE FROM audit_log",
    ],
)
def test_app_role_cannot(sessions, tenant_id, statement):
    with pytest.raises(DatabaseError, match="permission denied|must be owner"):
        with sessions.begin() as session:
            session.execute(text(statement))


def test_ledger_is_append_only_even_for_the_owner(sessions, tenant_id, migrator_engine):
    request_id = apply(sessions, tenant_id, date(2026, 6, 10))
    with sessions.begin() as session:
        make_service(session, tenant_id).approve(request_id, LATHA)
    with pytest.raises(DatabaseError, match="append only"):
        with migrator_engine.begin() as connection:
            connection.execute(text("UPDATE leave_ledger SET change = 100"))


def test_timeouts_are_set_for_the_app_role(sessions):
    with sessions() as session:
        assert session.scalar(text("SHOW statement_timeout")) == "4s"
        assert session.scalar(text("SHOW lock_timeout")) == "3s"


def test_lock_timeout_stops_waiting(sessions, tenant_id):
    with sessions.begin() as holder:
        SqlRepository(holder, tenant_id).get_balance(DIVYA, ANNUAL, 2026, for_update=True)
        start = time.perf_counter()
        with pytest.raises(OperationalError), sessions.begin() as session:
            SqlRepository(session, tenant_id).get_balance(DIVYA, ANNUAL, 2026, for_update=True)
        assert time.perf_counter() - start < 5


def test_seed_adds_only_missing_people(sessions, tenant_id, migrator_engine):
    from leavedesk.seed import DEMO_PEOPLE, seed_demo

    # an older database: the last demo person is not there yet (the app role cannot delete)
    with migrator_engine.begin() as connection:
        name = {"name": DEMO_PEOPLE[-1][0]}
        query = "SELECT id FROM employees WHERE name = :name"
        connection.execute(text(f"DELETE FROM users WHERE employee_id = ({query})"), name)
        connection.execute(text("DELETE FROM employees WHERE name = :name"), name)
    with sessions.begin() as session:
        seed_demo(session, "Demo company", "test-password")
        seed_demo(session, "Demo company", "test-password")
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(db.Employee)) == len(DEMO_PEOPLE)
        assert session.scalar(select(func.count()).select_from(db.User)) == len(DEMO_PEOPLE)
        manager = session.scalar(select(db.Employee).where(db.Employee.name == "Vikram Singh"))
        imran = session.scalar(select(db.Employee).where(db.Employee.name == "Imran Ali"))
        assert imran.manager_id == manager.id
