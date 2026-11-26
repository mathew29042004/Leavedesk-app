from datetime import UTC, datetime, timedelta

import jwt
import pytest

from leavedesk.api.security import check_password, hash_password

PASSWORD = "test-password"


def test_login_and_me(client, divya):
    response = client.get("/auth/me", headers=divya)
    assert response.status_code == 200
    assert response.json()["name"] == "Divya Nair"
    assert response.json()["role"] == "EMPLOYEE"


def test_wrong_password_and_unknown_email_look_the_same(client):
    wrong = client.post("/auth/login", json={"email": "divya@example.com", "password": "nope"})
    unknown = client.post("/auth/login", json={"email": "x@example.com", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "LOGIN_FAILED"


def test_login_checks_the_fields(client):
    response = client.post("/auth/login", json={"email": "not-an-email", "password": ""})
    assert response.status_code == 422
    assert len(response.json()["error"]["details"]) == 2


@pytest.mark.parametrize(
    "path",
    ["/auth/me", "/employees/3/balance", "/leave-requests", "/leave-requests/1", "/notifications"],
)
def test_routes_need_a_token(client, path):
    assert client.get(path).status_code == 401


def test_bad_tokens(client):
    later = datetime.now(UTC) + timedelta(hours=1)
    before = datetime.now(UTC) - timedelta(hours=1)
    tokens = [
        "abc",
        jwt.encode({"sub": "3", "exp": later}, "another-secret-another-secret-123", "HS256"),
        jwt.encode({"sub": "3", "exp": before}, "t" * 40, "HS256"),
        jwt.encode({"sub": "3", "exp": later}, None, "none"),
        jwt.encode({"sub": "999", "exp": later}, "t" * 40, "HS256"),
    ]
    for token in tokens:
        response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401


def test_passwords_are_hashed_with_argon2():
    hashed = hash_password(PASSWORD)
    assert hashed.startswith("$argon2id$")
    assert check_password(PASSWORD, hashed)
    assert not check_password("wrong", hashed)


def test_every_response_has_a_request_id(client, caplog):
    caplog.set_level("INFO", "leavedesk.api")
    response = client.get("/health")
    assert response.headers["X-Request-ID"] in caplog.text
    assert "GET /health 200" in caplog.text


def test_unexpected_error_hides_the_details(client, app, divya):
    def broken():
        raise RuntimeError("secret detail")

    app.add_api_route("/broken", broken)
    response = client.get("/broken")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "SERVER_ERROR"
    assert "secret detail" not in response.text


def test_unknown_path_uses_the_error_shape(client):
    assert client.get("/nothing").json()["error"]["code"] == "NOT_FOUND"
