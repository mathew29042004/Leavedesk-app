from datetime import date
from decimal import Decimal

import pytest

from leavedesk.domain.cover import TeamCover
from leavedesk.domain.exceptions import TeamTooShortError
from leavedesk.domain.models import DayPart, Employee, Holiday, LeaveStatus, LeaveType, Manager
from leavedesk.domain.policies import all_policies
from leavedesk.domain.repository import InMemoryRepository
from leavedesk.domain.service import LeaveService

TODAY = date(2026, 6, 1)  # a Monday
WED, THU, FRI = date(2026, 6, 10), date(2026, 6, 11), date(2026, 6, 12)
LATHA, DIVYA, JOEL = 1, 2, 3


@pytest.fixture
def repo():
    repo = InMemoryRepository(
        [
            Manager(id=LATHA, name="Latha", email="latha@example.com", department="Eng"),
            Employee(
                id=DIVYA,
                name="Divya",
                email="divya@example.com",
                department="Eng",
                manager_id=LATHA,
            ),
            Employee(
                id=JOEL, name="Joel", email="joel@example.com", department="Eng", manager_id=LATHA
            ),
        ]
    )
    repo.min_present["Eng"] = 2
    return repo


@pytest.fixture
def service(repo):
    return LeaveService(repo, all_policies(), lambda notifications: None, today=lambda: TODAY)


def apply(service, employee_id, start, end=None, day_part=DayPart.FULL):
    request = service.apply(
        employee_id, LeaveType.ANNUAL, start, end or start, "Family", day_part=day_part
    )
    return request.id


def test_first_person_away_is_fine(service, repo):
    service.approve(apply(service, DIVYA, WED), LATHA)
    assert repo.get_request(1).status == LeaveStatus.APPROVED


def test_second_person_on_the_same_day_is_refused(service, repo):
    service.approve(apply(service, DIVYA, WED, THU), LATHA)
    joel = apply(service, JOEL, THU, FRI)
    with pytest.raises(TeamTooShortError, match="Eng needs 2 people at work, on 11 Jun 2026"):
        service.approve(joel, LATHA)
    assert repo.get_request(joel).status == LeaveStatus.PENDING


def test_other_days_are_fine(service):
    service.approve(apply(service, DIVYA, WED), LATHA)
    service.approve(apply(service, JOEL, THU), LATHA)


def test_two_half_days_fit_when_only_half_is_left(service, repo):
    repo.min_present["Eng"] = 2
    service.approve(apply(service, DIVYA, WED, day_part=DayPart.MORNING), LATHA)
    # 3 people, 0.5 away: 2.5 at work, one more half day leaves 2
    service.approve(apply(service, JOEL, WED, day_part=DayPart.AFTERNOON), LATHA)


def test_holidays_and_weekends_do_not_count(service, repo):
    repo.holidays = [Holiday(day=THU, name="Festival")]
    service.approve(apply(service, DIVYA, WED, THU), LATHA)
    # Joel's leave covers the holiday and the weekend, Divya was away on neither
    service.approve(apply(service, JOEL, THU, date(2026, 6, 14)), LATHA)


def test_no_rule_means_no_limit(service, repo):
    repo.min_present["Eng"] = 0
    service.approve(apply(service, DIVYA, WED), LATHA)
    service.approve(apply(service, JOEL, WED), LATHA)


def test_short_days_warn_before_applying(service):
    service.approve(apply(service, DIVYA, WED, THU), LATHA)
    assert service.short_days(JOEL, WED, FRI, DayPart.FULL) == [WED, THU]
    assert service.short_days(JOEL, FRI, FRI, DayPart.FULL) == []


def test_own_leave_is_not_counted_against_yourself(service):
    service.approve(apply(service, DIVYA, WED), LATHA)
    assert service.short_days(DIVYA, WED, WED, DayPart.FULL) == []


def test_cover_counts_people_at_work():
    cover = TeamCover("Eng", headcount=4, min_present=2)
    cover.away = {WED: Decimal("1.5")}
    assert cover.present(WED) == Decimal("2.5")
    assert cover.short_days([WED, THU], Decimal(1)) == [WED]
