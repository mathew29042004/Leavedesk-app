"""Saves the holidays of one year. Run: python -m leavedesk.import_holidays 2027

Takes the public holidays from Google's India calendar, then the company's own list.
"""

import sys
from datetime import date
from pathlib import Path
from urllib.request import urlopen

from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from leavedesk.db.models import Holiday
from leavedesk.seed import find_tenant_id
from leavedesk.settings import Settings

CALENDAR_URL = (
    "https://calendar.google.com/calendar/ical/"
    "en.indian%23holiday%40group.v.calendar.google.com/public/basic.ics"
)


def read_calendar(text: str, year: int) -> dict[date, str]:
    holidays = {}
    # a long line continues on the next line, which starts with a space
    text = text.replace("\r\n", "\n").replace("\n ", "")
    for event in text.split("BEGIN:VEVENT")[1:]:
        fields = {}
        for line in event.splitlines():
            key, _, value = line.partition(":")
            fields[key.split(";")[0]] = value
        if not fields["DESCRIPTION"].startswith("Public holiday"):
            continue
        day = date.fromisoformat(fields["DTSTART"])
        if day.year != year:
            continue
        name = fields["SUMMARY"].replace("\\,", ",")
        # two festivals can be on the same day
        if day in holidays:
            holidays[day] += f", {name}"
        else:
            holidays[day] = name
    return holidays


def add_company_days(holidays: dict[date, str], text: str, year: int) -> None:
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("-"):
            holidays.pop(date.fromisoformat(line[1:].strip()), None)
            continue
        day_text, _, name = line.partition(" ")
        day = date.fromisoformat(day_text)
        if day.year == year:
            holidays[day] = name.strip() or "Holiday"


def save_holidays(session: Session, tenant_id: int, year: int, holidays: dict[date, str]) -> None:
    first = date(year, 1, 1)
    last = date(year, 12, 31)
    session.execute(
        delete(Holiday).where(Holiday.tenant_id == tenant_id, Holiday.day.between(first, last))
    )
    for day, name in holidays.items():
        session.add(Holiday(tenant_id=tenant_id, day=day, name=name))


def find_company_file() -> Path:
    # /app/holidays in Docker, next to the backend folder otherwise
    here = Path("holidays/extra_holidays.txt")
    if here.exists():
        return here
    return Path("../holidays/extra_holidays.txt")


def main():
    year = int(sys.argv[1])
    with urlopen(CALENDAR_URL, timeout=20) as response:
        holidays = read_calendar(response.read().decode(), year)
    if not holidays:
        # keep the old list if Google has nothing for this year
        sys.exit(f"The calendar has no public holidays for {year}, nothing was changed.")
    add_company_days(holidays, find_company_file().read_text(), year)

    settings = Settings()
    engine = create_engine(settings.migration_url.get_secret_value())
    with Session(engine) as session, session.begin():
        tenant_id = find_tenant_id(session, settings.tenant_name)
        save_holidays(session, tenant_id, year, holidays)
    for day in sorted(holidays):
        print(day, holidays[day])
    print(f"{len(holidays)} holidays saved for {year}")


if __name__ == "__main__":
    main()
