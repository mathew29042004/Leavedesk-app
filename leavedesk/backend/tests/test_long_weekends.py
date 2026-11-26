from datetime import date

import pytest

from leavedesk.domain.long_weekends import find_long_weekends
from leavedesk.domain.models import Holiday

START = date(2027, 1, 1)


def find(*days, end=date(2027, 12, 31), first_leave_day=START):
    holidays = [Holiday(day=day, name="Festival") for day in days]
    return find_long_weekends(START, end, first_leave_day, holidays)


def test_tuesday_holiday_needs_the_monday():
    found = find(date(2027, 1, 26))
    assert len(found) == 1
    assert (found[0].leave_start, found[0].leave_end) == (date(2027, 1, 25), date(2027, 1, 25))
    assert (found[0].off_start, found[0].off_end) == (date(2027, 1, 23), date(2027, 1, 26))
    assert (found[0].leave_days, found[0].days_off) == (1, 4)
    assert found[0].holidays == ["Festival"]


def test_wednesday_holiday_can_join_either_weekend():
    found = find(date(2027, 5, 26))
    assert [(item.leave_days, item.days_off) for item in found] == [(2, 5), (2, 5)]


def test_thursday_holiday_needs_the_friday():
    found = find(date(2027, 5, 20))
    assert [item.leave_start for item in found] == [date(2027, 5, 21)]


@pytest.mark.parametrize("day", [date(2027, 3, 22), date(2027, 3, 26), date(2027, 8, 15)])
def test_monday_friday_and_weekend_holidays_need_no_leave(day):
    assert find(day) == []


def test_two_holidays_around_a_weekend():
    found = find(date(2027, 3, 25), date(2027, 3, 30))
    assert [item.leave_start for item in found] == [date(2027, 3, 26), date(2027, 3, 29)]


def test_three_days_off_are_not_enough():
    # Tuesday and Thursday: the Wednesday alone gives only three days off
    starts = [item.leave_start for item in find(date(2027, 5, 18), date(2027, 5, 20))]
    assert starts == [date(2027, 5, 17), date(2027, 5, 21)]


def test_leave_inside_the_notice_is_left_out():
    assert find(date(2027, 1, 26), first_leave_day=date(2027, 1, 26)) == []


def test_leave_over_two_years_is_left_out():
    # Wednesday 31 December and Thursday 1 January would be one leave over two years
    holidays = [
        Holiday(day=date(2025, 12, 30), name="Tuesday"),
        Holiday(day=date(2026, 1, 2), name="Friday"),
    ]
    start = date(2025, 12, 1)
    found = find_long_weekends(start, date(2026, 1, 31), start, holidays)
    assert [item.leave_start for item in found] == [date(2025, 12, 29)]


def test_no_holidays_no_suggestions():
    assert find() == []
