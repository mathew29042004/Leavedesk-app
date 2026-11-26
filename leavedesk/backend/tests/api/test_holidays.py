from datetime import date

from leavedesk.import_holidays import add_company_days, read_calendar

CALENDAR = """BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART;VALUE=DATE:20260611
DESCRIPTION:Public holiday
SUMMARY:Festival\\, first
  day
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:20260612
DESCRIPTION:Observance\\nTo hide observances
SUMMARY:Not a day off
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:20270611
DESCRIPTION:Public holiday
SUMMARY:Next year
END:VEVENT
END:VCALENDAR
"""


def test_read_calendar_takes_only_public_holidays():
    assert read_calendar(CALENDAR, 2026) == {date(2026, 6, 11): "Festival, first day"}


def test_two_holidays_on_one_day_keep_both_names():
    other = CALENDAR.replace("20270611", "20260611")
    holidays = read_calendar(other, 2026)
    assert holidays == {date(2026, 6, 11): "Festival, first day, Next year"}


def test_company_days_add_and_remove():
    holidays = {date(2026, 6, 11): "Festival"}
    text = "# comment\n\n2026-08-26 Onam\n2027-08-26 Next year\n-2026-06-11\n"
    add_company_days(holidays, text, 2026)
    assert holidays == {date(2026, 8, 26): "Onam"}


def test_holiday_is_not_counted(apply, save):
    save({date(2026, 6, 11): "Festival"})
    assert apply("2026-06-10", "2026-06-12").json()["days"] == 2
    response = apply("2026-06-11")
    assert response.status_code == 422


def test_list_is_upcoming_and_in_order(client, divya, save):
    save({date(2026, 8, 26): "Onam", date(2026, 6, 11): "Festival", date(2026, 1, 1): "Past"})
    response = client.get("/holidays", headers=divya)
    assert [item["name"] for item in response.json()] == ["Festival", "Onam"]
    assert client.get("/holidays").status_code == 401


def test_saving_again_replaces_the_year(client, divya, save):
    save({date(2026, 6, 11): "Festival"})
    save({date(2026, 6, 12): "Moved"})
    items = client.get("/holidays", headers=divya).json()
    assert items == [{"day": "2026-06-12", "name": "Moved"}]
