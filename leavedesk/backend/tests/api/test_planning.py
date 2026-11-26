from datetime import date

import pytest


@pytest.fixture
def approved(client, latha, apply):
    def do_approve(start, end=None, **extra):
        request_id = apply(start, end, **extra).json()["id"]
        client.post(f"/leave-requests/{request_id}/approve", headers=latha)

    return do_approve


def calendar(client, headers, month="2026-06"):
    return client.get("/team-calendar", params={"month": month}, headers=headers)


def test_long_weekends_use_the_saved_holidays(client, divya, save):
    # today is 1 June, so Friday 5 June is inside the 7 days' notice
    save({date(2026, 8, 27): "Late", date(2026, 6, 16): "Early", date(2026, 6, 4): "Too soon"})
    items = client.get("/long-weekends", headers=divya).json()
    assert [item["leave_start"] for item in items] == ["2026-06-15", "2026-08-28"]
    assert items[0] == {
        "leave_start": "2026-06-15",
        "leave_end": "2026-06-15",
        "leave_days": 1,
        "off_start": "2026-06-13",
        "off_end": "2026-06-16",
        "days_off": 4,
        "holidays": ["Early"],
    }
    assert client.get("/long-weekends").status_code == 401


def test_a_suggestion_can_be_applied_for(client, divya, apply, save):
    save({date(2026, 6, 16): "Festival"})
    item = client.get("/long-weekends", headers=divya).json()[0]
    request = apply(item["leave_start"], item["leave_end"]).json()
    assert request["days"] == item["leave_days"]


def test_calendar_shows_approved_leave_and_holidays(client, latha, apply, approved, save):
    save({date(2026, 6, 16): "Festival", date(2026, 7, 1): "Next month"})
    approved("2026-06-29", "2026-07-02")
    apply("2026-06-10")
    assert calendar(client, latha).json() == {
        "holidays": [{"day": "2026-06-16", "name": "Festival"}],
        "leave": [
            {
                "employee_name": "Divya Nair",
                "start_date": "2026-06-29",
                "end_date": "2026-07-02",
                "day_part": "FULL",
            }
        ],
    }
    assert len(calendar(client, latha, "2026-07").json()["leave"]) == 1
    assert calendar(client, latha, "2026-08").json()["leave"] == []


def test_calendar_leaves_out_other_teams(client, arun, approved):
    approved("2026-06-10")
    assert calendar(client, arun).json()["leave"] == []


def test_calendar_is_only_for_managers(client, divya):
    assert calendar(client, divya).status_code == 403
    assert client.get("/team-calendar", params={"month": "2026-06"}).status_code == 401


@pytest.mark.parametrize("month", ["", "2026-13", "2026-6", "1999-01", "June", "2026-06-01"])
def test_calendar_refuses_a_bad_month(client, latha, month):
    assert calendar(client, latha, month).status_code == 422
