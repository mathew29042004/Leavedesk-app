from datetime import date, timedelta
from decimal import Decimal


def is_weekend(day: date) -> bool:
    return day.weekday() >= 5


def working_dates(start: date, end: date, holidays: set[date]) -> list[date]:
    dates = []
    day = start
    while day <= end:
        if not is_weekend(day) and day not in holidays:
            dates.append(day)
        day += timedelta(days=1)
    return dates


def working_days(start: date, end: date, holidays: set[date]) -> int:
    return len(working_dates(start, end, holidays))


def leave_days(start: date, end: date, half_day: bool, holidays: set[date]) -> Decimal:
    days = Decimal(working_days(start, end, holidays))
    if half_day and days > 0:
        return Decimal("0.5")
    return days


def overlaps(start_a: date, end_a: date, start_b: date, end_b: date) -> bool:
    return start_a <= end_b and start_b <= end_a
