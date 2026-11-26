import pytest


def code(response):
    return response.json()["error"]["code"]


def annual_left(client, headers):
    balances = client.get("/employees/3/balance", headers=headers).json()
    return next(b["remaining"] for b in balances if b["leave_type"] == "ANNUAL")


def test_balance(client, divya, latha, arun):
    assert annual_left(client, divya) == 24
    assert annual_left(client, latha) == 24
    assert client.get("/employees/3/balance", headers=arun).status_code == 403
    assert client.get("/employees/4/balance", headers=divya).status_code == 403
    assert client.get("/employees/99/balance", headers=divya).status_code == 404


def test_apply(apply):
    response = apply("2026-06-12", "2026-06-15")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["days"] == 2
    assert body["employee_name"] == "Divya Nair"


def test_overlap_is_409(apply):
    apply("2026-06-10", "2026-06-12")
    response = apply("2026-06-12")
    assert response.status_code == 409
    assert code(response) == "OVERLAPPING_LEAVE"


@pytest.mark.parametrize(
    "start, end, extra, expected",
    [
        ("2026-06-12", "2026-06-10", {}, "INVALID_REQUEST"),
        ("2026-06-13", "2026-06-14", {}, "INVALID_REQUEST"),
        ("2026-06-10", "2026-06-11", {"day_part": "MORNING"}, "INVALID_REQUEST"),
        ("2026-06-02", "2026-06-02", {}, "POLICY_VIOLATION"),
        ("2026-09-01", "2026-10-16", {}, "INSUFFICIENT_BALANCE"),
        ("2026-06-10", "2026-06-10", {"reason": "hi"}, "VALIDATION_ERROR"),
        ("2026-06-10", "2026-06-10", {"leave_type": "OTHER"}, "VALIDATION_ERROR"),
        ("not-a-date", "2026-06-10", {}, "VALIDATION_ERROR"),
    ],
)
def test_bad_requests_are_422(apply, start, end, extra, expected):
    response = apply(start, end, **extra)
    assert response.status_code == 422
    assert code(response) == expected


def test_same_idempotency_key_returns_the_first_request(client, divya):
    data = {
        "leave_type": "ANNUAL",
        "start_date": "2026-06-10",
        "end_date": "2026-06-10",
        "reason": "Family function",
    }
    headers = {**divya, "Idempotency-Key": "abc"}
    first = client.post("/leave-requests", json=data, headers=headers).json()
    second = client.post("/leave-requests", json=data, headers=headers).json()
    assert first["id"] == second["id"]
    assert len(client.get("/leave-requests", headers=divya).json()["items"]) == 1


def test_list_filters_and_sorts(client, divya, latha, apply):
    first = apply("2026-06-10").json()["id"]
    second = apply("2026-06-17").json()["id"]
    client.post(f"/leave-requests/{first}/approve", headers=latha)

    def ids(query, headers=divya):
        items = client.get(f"/leave-requests{query}", headers=headers).json()["items"]
        return [item["id"] for item in items]

    assert ids("") == [second, first]
    assert ids("?sort=date") == [first, second]
    assert ids("?status=PENDING") == [second]
    assert ids("?status=PENDING", latha) == [second]
    assert ids("?employee_id=3", latha) == [second, first]
    assert ids("?employee_id=4", latha) == []
    assert ids("?employee_id=1", latha) == []


def test_list_pages(client, divya, apply):
    for day in ["2026-06-10", "2026-06-11", "2026-06-12", "2026-06-15", "2026-06-16"]:
        apply(day)
    for sort in ["date", "-date"]:
        seen = []
        cursor = None
        while True:
            params = {"limit": 2, "sort": sort}
            if cursor:
                params["cursor"] = cursor
            page = client.get("/leave-requests", params=params, headers=divya).json()
            seen += [item["start_date"] for item in page["items"]]
            cursor = page["next_cursor"]
            if cursor is None:
                break
        assert len(seen) == 5
        assert seen == sorted(seen, reverse=sort == "-date")


def test_bad_list_parameters(client, divya, arun):
    assert client.get("/leave-requests?limit=0", headers=divya).status_code == 422
    assert client.get("/leave-requests?employee_id=4", headers=divya).status_code == 403
    assert client.get("/leave-requests?employee_id=3", headers=arun).status_code == 403


def test_bad_cursor_is_400(client, divya, apply):
    apply()
    response = client.get("/leave-requests?cursor=zzz", headers=divya)
    assert response.status_code == 400
    assert code(response) == "BAD_REQUEST"


def test_get_one(client, divya, latha, arun, apply):
    request_id = apply().json()["id"]
    path = f"/leave-requests/{request_id}"
    assert client.get(path, headers=divya).status_code == 200
    assert client.get(path, headers=latha).status_code == 200
    assert client.get(path, headers=arun).status_code == 404
    assert client.get("/leave-requests/999", headers=divya).status_code == 404


def test_approve_drops_the_balance(client, divya, latha, apply):
    request_id = apply("2026-06-10", "2026-06-12").json()["id"]
    response = client.post(f"/leave-requests/{request_id}/approve", headers=latha)
    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED"
    assert annual_left(client, divya) == 21


def test_only_the_manager_can_decide(client, divya, arun, apply):
    path = f"/leave-requests/{apply().json()['id']}"
    for headers in (divya, arun):
        assert client.post(f"{path}/approve", headers=headers).status_code == 403
        response = client.post(f"{path}/reject", json={"reason": "No"}, headers=headers)
        assert response.status_code == 403


def test_decide_missing_request(client, latha):
    assert client.post("/leave-requests/999/approve", headers=latha).status_code == 404


def test_decide_twice_is_409(client, latha, apply):
    path = f"/leave-requests/{apply().json()['id']}"
    client.post(f"{path}/approve", headers=latha)
    response = client.post(f"{path}/approve", headers=latha)
    assert response.status_code == 409
    assert code(response) == "INVALID_TRANSITION"
    assert client.post(f"{path}/reject", json={"reason": "No"}, headers=latha).status_code == 409


def test_old_version_is_409(client, latha, apply):
    path = f"/leave-requests/{apply().json()['id']}/approve"
    response = client.post(path, json={"version": 50}, headers=latha)
    assert response.status_code == 409
    assert code(response) == "STALE_REQUEST"
    assert client.post(path, json={"version": 1}, headers=latha).status_code == 200


def test_approve_without_enough_balance_is_409(client, latha, apply):
    first = apply("2026-07-01", "2026-07-21").json()["id"]
    second = apply("2026-08-03", "2026-08-14").json()["id"]
    assert client.post(f"/leave-requests/{first}/approve", headers=latha).status_code == 200
    response = client.post(f"/leave-requests/{second}/approve", headers=latha)
    assert response.status_code == 409
    assert code(response) == "BALANCE_TOO_LOW"


def test_reject(client, divya, latha, apply):
    path = f"/leave-requests/{apply().json()['id']}/reject"
    assert client.post(path, json={"reason": "  "}, headers=latha).status_code == 422
    assert client.post(path, json={}, headers=latha).status_code == 422
    response = client.post(path, json={"reason": "Release week"}, headers=latha)
    assert response.json()["status"] == "REJECTED"
    assert response.json()["decision_note"] == "Release week"
    assert annual_left(client, divya) == 24


def test_cancel(client, divya, latha, apply):
    path = f"/leave-requests/{apply().json()['id']}"
    assert client.delete(path, headers=latha).status_code == 403
    assert client.delete(path, headers=divya).json()["status"] == "CANCELLED"
    assert client.delete(path, headers=divya).status_code == 409
    assert client.delete("/leave-requests/999", headers=divya).status_code == 404
