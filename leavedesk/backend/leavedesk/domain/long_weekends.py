from datetime import date, timedelta

from pydantic import BaseModel

from leavedesk.domain.dates import is_weekend
from leavedesk.domain.models import Holiday

MAX_LEAVE_DAYS = 2
MIN_DAYS_OFF = 4
ONE_DAY = timedelta(days=1)


class LongWeekend(BaseModel):
    """Take leave_days days of leave and be off for days_off days."""

    leave_start: date
    leave_end: date
    leave_days: int
    off_start: date
    off_end: date
    days_off: int
    holidays: list[str]


def free_blocks(start: date, end: date, holidays: set[date]) -> list[list[date]]:
    """Weekend days and holidays that follow each other are one block."""
    blocks = []
    block = []
    day = start
    while day <= end:
        if is_weekend(day) or day in holidays:
            block.append(day)
        elif block:
            blocks.append(block)
            block = []
        day += ONE_DAY
    if block:
        blocks.append(block)
    return blocks


def find_long_weekends(
    start: date, end: date, first_leave_day: date, holidays: list[Holiday]
) -> list[LongWeekend]:
    found = []
    blocks = free_blocks(start, end, {holiday.day for holiday in holidays})
    for i in range(len(blocks) - 1):
        off_start = blocks[i][0]
        off_end = blocks[i + 1][-1]
        # the working days between two blocks are the leave to take
        leave_start = blocks[i][-1] + ONE_DAY
        leave_end = blocks[i + 1][0] - ONE_DAY
        leave_days = (leave_end - leave_start).days + 1
        days_off = (off_end - off_start).days + 1
        names = [item.name for item in holidays if off_start <= item.day <= off_end]

        if leave_start < first_leave_day:
            continue
        if leave_start.year != leave_end.year:
            continue
        if leave_days > MAX_LEAVE_DAYS or days_off < MIN_DAYS_OFF or not names:
            continue
        found.append(
            LongWeekend(
                leave_start=leave_start,
                leave_end=leave_end,
                leave_days=leave_days,
                off_start=off_start,
                off_end=off_end,
                days_off=days_off,
                holidays=names,
            )
        )
    return found
