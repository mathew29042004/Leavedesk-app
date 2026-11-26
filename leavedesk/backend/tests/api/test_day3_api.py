from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from leavedesk.db import models as db

PASSWORD = "test-password"


def try_login(client, password):
    data = {"email": "divya@example.com", "password": password}
    return client.post("/auth/login", json=data)


def test_account_locks_after_five_wrong_passwords(client, app):
    wrong = [try_login(client, "wrong") for _ in range(5)]
    locked = try_login(client, PASSWORD)
    assert locked.status_code == 401
    assert locked.json() == wrong[0].json()

    earlier = datetime.now(UTC) - timedelta(minutes=1)
    with app.state.sessions.begin() as session:
        session.execute(update(db.User).values(locked_until=earlier))
    assert try_login(client, PASSWORD).status_code == 200


def test_right_password_resets_the_count(client):
    for _ in range(2):
        for _ in range(4):
            try_login(client, "wrong")
        assert try_login(client, PASSWORD).status_code == 200


def test_search_employees(client, divya, latha):
    found = client.get("/employees?search=nair", headers=latha).json()
    assert [e["name"] for e in found] == ["Divya Nair"]
    assert client.get("/employees?search=%25%25", headers=latha).json() == []
    assert client.get("/employees?search=nair", headers=divya).status_code == 403
    assert client.get("/employees?search=a", headers=latha).status_code == 422
