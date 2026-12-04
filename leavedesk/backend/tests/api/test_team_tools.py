import pytest


@pytest.fixture
def joel(login):
    return login("joel")


def approve(client, headers, request_id):
    return client.post(f"/leave-requests/{request_id}/approve", headers=headers)


def test_clashes_show_approved_leave_of_the_team(client, latha, joel, apply):
    other = apply("2026-06-10", "2026-06-12", headers=joel).json()["id"]
    mine = apply("2026-06-12").json()["id"]
    path = f"/leave-requests/{mine}/clashes"
    assert client.get(path, headers=latha).json() == []

    approve(client, latha, other)
    clashes = client.get(path, headers=latha).json()
    assert clashes == [
        {"employee_name": "Joel Mathew", "start_date": "2026-06-10", "end_date": "2026-06-12"}
    ]


def test_clashes_ignore_other_dates_and_own_leave(client, latha, joel, apply):
    approve(client, latha, apply("2026-06-17", headers=joel).json()["id"])
    approve(client, latha, apply("2026-06-10").json()["id"])
    mine = apply("2026-06-12").json()["id"]
    assert client.get(f"/leave-requests/{mine}/clashes", headers=latha).json() == []


def test_clashes_are_only_for_the_manager(client, divya, arun, latha, apply):
    path = f"/leave-requests/{apply().json()['id']}/clashes"
    assert client.get(path, headers=divya).status_code == 403
    assert client.get(path, headers=arun).status_code == 404
    assert client.get("/leave-requests/999/clashes", headers=latha).status_code == 404


@pytest.mark.parametrize(
    "start, end, part, days",
    [
        ("2026-06-12", "2026-06-15", "FULL", 2),
        ("2026-06-12", "2026-06-12", "MORNING", 0.5),
        ("2026-06-13", "2026-06-14", "FULL", 0),
    ],
)
def test_days_preview(client, divya, start, end, part, days):
    params = {"start_date": start, "end_date": end, "day_part": part}
    assert client.get("/leave-days", params=params, headers=divya).json() == {"days": days}


@pytest.mark.parametrize(
    "start, end", [("2026-06-12", "2026-06-10"), ("0001-01-01", "9999-12-31"), ("x", "2026-06-10")]
)
def test_days_preview_refuses_bad_dates(client, divya, start, end):
    params = {"start_date": start, "end_date": end}
    assert client.get("/leave-days", params=params, headers=divya).status_code == 422


def test_approve_refuses_when_the_team_would_be_too_short(client, latha, joel, apply):
    approve(client, latha, apply("2026-06-10").json()["id"])
    second = apply("2026-06-10", headers=joel).json()["id"]
    response = approve(client, latha, second)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TEAM_TOO_SHORT"
    assert "Engineering needs 2 people at work" in response.json()["error"]["message"]


def test_cover_warns_before_applying(client, latha, joel, apply):
    approve(client, latha, apply("2026-06-10", "2026-06-11").json()["id"])
    params = {"start_date": "2026-06-09", "end_date": "2026-06-12"}
    response = client.get("/leave-cover", params=params, headers=joel)
    assert response.json() == {"short_days": ["2026-06-10", "2026-06-11"]}
    assert client.get("/leave-cover", params=params).status_code == 401
