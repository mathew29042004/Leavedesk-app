from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from leavedesk.api.deps import Credentials, CurrentUser, Repository, user_id_from_token
from leavedesk.api.schemas import CountOut, NotificationOut, NotificationPage
from leavedesk.api.stream import event_stream
from leavedesk.db.cursors import notification_cursor
from leavedesk.domain.exceptions import NotFoundError

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: CurrentUser,
    repo: Repository,
    unread: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> NotificationPage:
    found = repo.list_notifications(user.id, unread, limit + 1, cursor)
    page = found[:limit]
    next_cursor = notification_cursor(page[-1]) if len(found) > limit else None
    items = [NotificationOut(**item.model_dump()) for item in page]
    return NotificationPage(items=items, next_cursor=next_cursor)


@router.get("/stream")
def stream(
    request: Request, credentials: Credentials, access_token: str | None = None
) -> StreamingResponse:
    token = credentials.credentials if credentials else access_token
    user_id = user_id_from_token(request, token)
    state = request.app.state
    events = event_stream(state.broker, user_id, state.settings.stream_keepalive_seconds)
    return StreamingResponse(
        events, media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.post("/read-all")
def read_all(user: CurrentUser, repo: Repository) -> CountOut:
    with repo.transaction():
        return CountOut(count=repo.mark_all_read(user.id))


@router.post("/{notification_id}/read")
def read_one(notification_id: int, user: CurrentUser, repo: Repository) -> NotificationOut:
    with repo.transaction():
        item = repo.mark_read(notification_id, user.id)
    if item is None:
        raise NotFoundError("notification not found")
    return NotificationOut(**item.model_dump())
