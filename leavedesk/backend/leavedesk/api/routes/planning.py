from calendar import monthrange
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request

from leavedesk.api.deps import CurrentManager, CurrentUser, Repository
from leavedesk.api.schemas import TeamCalendarOut, TeamLeaveOut
from leavedesk.domain.long_weekends import LongWeekend, find_long_weekends
from leavedesk.domain.policies import AnnualLeavePolicy

router = APIRouter(tags=["planning"])


@router.get("/long-weekends")
def long_weekends(request: Request, user: CurrentUser, repo: Repository) -> list[LongWeekend]:
    today = request.app.state.today()
    end = date(today.year + 1, 12, 31)
    first_leave_day = today + timedelta(days=AnnualLeavePolicy.notice_days)
    return find_long_weekends(today, end, first_leave_day, repo.get_holidays(today, end))


@router.get("/team-calendar")
def team_calendar(
    month: Annotated[str, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")],
    manager: CurrentManager,
    repo: Repository,
) -> TeamCalendarOut:
    start = date.fromisoformat(f"{month}-01")
    end = start.replace(day=monthrange(start.year, start.month)[1])
    team = {member.id: member.name for member in repo.get_team(manager.id)}
    leave = []
    for item in repo.approved_between(list(team), start, end):
        leave.append(
            TeamLeaveOut(
                employee_name=team[item.employee_id],
                start_date=item.start_date,
                end_date=item.end_date,
                day_part=item.day_part,
            )
        )
    return TeamCalendarOut(holidays=repo.get_holidays(start, end), leave=leave)
