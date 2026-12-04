from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from leavedesk.domain.exceptions import TeamTooShortError
from leavedesk.domain.models import DayPart, LeaveRequest


def day_amount(day_part: DayPart) -> Decimal:
    """How much of a day a person is away: 1, or 0.5 for a half day."""
    return Decimal(1) if day_part == DayPart.FULL else Decimal("0.5")


@dataclass
class TeamCover:
    """How many people of a department are at work on each day."""

    department: str
    headcount: int
    min_present: int
    # approved leave per date, for example {date(2026, 6, 10): Decimal("1.5")}
    away: dict[date, Decimal] = field(default_factory=dict)

    def add_leave(self, request: LeaveRequest, start: date, end: date) -> None:
        day = max(request.start_date, start)
        while day <= min(request.end_date, end):
            self.away[day] = self.away.get(day, Decimal(0)) + day_amount(request.day_part)
            day += timedelta(days=1)

    def present(self, day: date) -> Decimal:
        return self.headcount - self.away.get(day, Decimal(0))

    def short_days(self, days: list[date], amount: Decimal) -> list[date]:
        """The days on which one more person away would leave too few at work."""
        return [day for day in days if self.present(day) - amount < self.min_present]

    def check(self, days: list[date], amount: Decimal) -> None:
        short = self.short_days(days, amount)
        if short:
            first = short[0]
            left = self.present(first) - amount
            raise TeamTooShortError(
                f"{self.department} needs {self.min_present} people at work, "
                f"on {first:%d %b %Y} only {left.normalize()} would be left"
            )
