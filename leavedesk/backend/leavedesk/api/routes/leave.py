from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Request

from leavedesk.api.deps import CurrentManager, CurrentUser, Repository, Service
from leavedesk.api.errors import ApiError
from leavedesk.api.schemas import (
    ApproveIn,
    BalanceOut,
    ClashOut,
    CoverOut,
    DaysOut,
    EmployeeOut,
    LeaveIn,
    LeaveOut,
    LeavePage,
    RejectIn,
)
from leavedesk.db.cursors import request_cursor
from leavedesk.domain.exceptions import (
    InsufficientBalanceError,
    NotAllowedError,
    NotFoundError,
    OverlappingLeaveError,
)
from leavedesk.domain.models import (
    DayPart,
    HistoryStep,
    Holiday,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
)
from leavedesk.domain.repository import LeaveRepository

router = APIRouter(tags=["leave"])


def to_out(repo: LeaveRepository, request: LeaveRequest) -> LeaveOut:
    return LeaveOut.build(request, repo.get_employee(request.employee_id).name)


@router.get("/employees")
def search_employees(
    search: Annotated[str, Query(min_length=2, max_length=100)],
    manager: CurrentManager,
    repo: Repository,
) -> list[EmployeeOut]:
    found = repo.search_employees(search)
    return [EmployeeOut(id=e.id, name=e.name, department=e.department) for e in found]


@router.get("/employees/{employee_id}/balance")
def get_balance(
    employee_id: int, request: Request, user: CurrentUser, repo: Repository
) -> list[BalanceOut]:
    employee = repo.get_employee(employee_id)
    if employee is None:
        raise NotFoundError("employee not found")
    if user.id not in (employee.id, employee.manager_id):
        raise NotAllowedError("you can only see your own team")
    year = request.app.state.today().year
    balances = []
    for leave_type in LeaveType:
        balance = repo.get_balance(employee_id, leave_type, year)
        balances.append(BalanceOut.build(balance))
    return balances


@router.get("/holidays")
def upcoming_holidays(request: Request, user: CurrentUser, repo: Repository) -> list[Holiday]:
    today = request.app.state.today()
    return repo.get_holidays(today, date(today.year + 1, 12, 31))


@router.get("/leave-days")
def preview_days(
    start_date: date,
    end_date: date,
    user: CurrentUser,
    service: Service,
    day_part: DayPart = DayPart.FULL,
) -> DaysOut:
    return DaysOut(days=service.count_days(start_date, end_date, day_part))


@router.get("/leave-cover")
def check_cover(
    start_date: date,
    end_date: date,
    user: CurrentUser,
    service: Service,
    day_part: DayPart = DayPart.FULL,
) -> CoverOut:
    return CoverOut(short_days=service.short_days(user.id, start_date, end_date, day_part))


@router.post("/leave-requests", status_code=201)
def create_request(
    data: LeaveIn,
    user: CurrentUser,
    repo: Repository,
    service: Service,
    idempotency_key: Annotated[str | None, Header(max_length=100)] = None,
) -> LeaveOut:
    if idempotency_key:
        existing = repo.find_by_key(user.id, idempotency_key)
        if existing:
            return to_out(repo, existing)
    try:
        with repo.transaction():
            request = service.apply(
                user.id,
                data.leave_type,
                data.start_date,
                data.end_date,
                data.reason,
                data.day_part,
                idempotency_key,
            )
    except OverlappingLeaveError:
        # the same key may have been saved by a double click a moment ago
        existing = repo.find_by_key(user.id, idempotency_key) if idempotency_key else None
        if existing is None:
            raise
        request = existing
    return to_out(repo, request)


@router.get("/leave-requests")
def list_requests(
    user: CurrentUser,
    repo: Repository,
    status: LeaveStatus | None = None,
    employee_id: int | None = None,
    sort: Literal["date", "-date"] = "-date",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> LeavePage:
    people = {user.id: user}
    if user.is_manager:
        for member in repo.get_team(user.id):
            people[member.id] = member

    if employee_id is not None:
        if employee_id not in people:
            raise NotAllowedError("you can only see your own team")
        ids = [employee_id]
    elif user.is_manager:
        ids = [person_id for person_id in people if person_id != user.id]
    else:
        ids = [user.id]

    # one extra row tells us if there is a next page
    found = repo.list_requests(ids, status, sort == "-date", limit + 1, cursor)
    page = found[:limit]
    next_cursor = request_cursor(page[-1]) if len(found) > limit else None
    items = [LeaveOut.build(item, people[item.employee_id].name) for item in page]
    return LeavePage(items=items, next_cursor=next_cursor)


@router.get("/leave-requests/{request_id}")
def get_request(request_id: int, user: CurrentUser, repo: Repository) -> LeaveOut:
    request = repo.get_request(request_id)
    if request is None:
        raise NotFoundError("leave request not found")
    employee = repo.get_employee(request.employee_id)
    if user.id not in (employee.id, employee.manager_id):
        raise NotFoundError("leave request not found")
    return LeaveOut.build(request, employee.name)


@router.get("/leave-requests/{request_id}/history")
def request_history(request_id: int, user: CurrentUser, repo: Repository) -> list[HistoryStep]:
    # the same check as reading the request
    get_request(request_id, user, repo)
    return repo.get_history(request_id)


@router.get("/leave-requests/{request_id}/clashes")
def find_clashes(request_id: int, manager: CurrentManager, repo: Repository) -> list[ClashOut]:
    request = repo.get_request(request_id)
    team = {member.id: member.name for member in repo.get_team(manager.id)}
    if request is None or request.employee_id not in team:
        raise NotFoundError("leave request not found")
    others = [person_id for person_id in team if person_id != request.employee_id]
    clashes = []
    for other in repo.approved_between(others, request.start_date, request.end_date):
        clashes.append(
            ClashOut(
                employee_name=team[other.employee_id],
                start_date=other.start_date,
                end_date=other.end_date,
            )
        )
    return clashes


@router.post("/leave-requests/{request_id}/approve")
def approve(
    request_id: int,
    manager: CurrentManager,
    repo: Repository,
    service: Service,
    data: ApproveIn | None = None,
) -> LeaveOut:
    version = data.version if data else None
    try:
        with repo.transaction():
            request = service.approve(request_id, manager.id, version)
    except InsufficientBalanceError as exc:
        raise ApiError(409, "BALANCE_TOO_LOW", str(exc)) from exc
    return to_out(repo, request)


@router.post("/leave-requests/{request_id}/reject")
def reject(
    request_id: int, data: RejectIn, manager: CurrentManager, repo: Repository, service: Service
) -> LeaveOut:
    with repo.transaction():
        request = service.reject(request_id, manager.id, data.reason, data.version)
    return to_out(repo, request)


@router.delete("/leave-requests/{request_id}")
def cancel(request_id: int, user: CurrentUser, repo: Repository, service: Service) -> LeaveOut:
    with repo.transaction():
        request = service.cancel(request_id, user.id)
    return to_out(repo, request)
