from collections.abc import Iterator
from typing import Annotated

from fastapi import BackgroundTasks, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from leavedesk.api.errors import ApiError
from leavedesk.api.security import read_token
from leavedesk.db.repository import SqlRepository
from leavedesk.domain.exceptions import NotAllowedError
from leavedesk.domain.models import Employee
from leavedesk.domain.policies import all_policies
from leavedesk.domain.service import LeaveService

bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session


def get_repository(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> SqlRepository:
    return SqlRepository(session, request.app.state.tenant_id)


def get_delivery(request: Request):
    return request.app.state.delivery


Repository = Annotated[SqlRepository, Depends(get_repository)]


def user_id_from_token(request: Request, token: str | None) -> int:
    secret = request.app.state.settings.jwt_secret.get_secret_value()
    user_id = read_token(token, secret) if token else None
    if user_id is None:
        raise ApiError(401, "NOT_AUTHENTICATED", "please sign in")
    return user_id


def get_current_user(request: Request, repo: Repository, credentials: Credentials) -> Employee:
    token = credentials.credentials if credentials else None
    employee = repo.get_employee(user_id_from_token(request, token))
    if employee is None:
        raise ApiError(401, "NOT_AUTHENTICATED", "please sign in")
    return employee


CurrentUser = Annotated[Employee, Depends(get_current_user)]


def get_current_manager(user: CurrentUser) -> Employee:
    if not user.is_manager:
        raise NotAllowedError("only managers can do this")
    return user


CurrentManager = Annotated[Employee, Depends(get_current_manager)]


def get_service(
    request: Request,
    repo: Repository,
    tasks: BackgroundTasks,
    delivery: Annotated[object, Depends(get_delivery)],
) -> LeaveService:
    def notify(notifications):
        repo.add_to_outbox(notifications)
        tasks.add_task(delivery.send, notifications)

    return LeaveService(repo, all_policies(), notify, request.app.state.today)


Service = Annotated[LeaveService, Depends(get_service)]
