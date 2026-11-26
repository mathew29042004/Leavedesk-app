import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from leavedesk.settings import Settings

HUGE = "9" * 20


@pytest.mark.parametrize(
    "path", [f"/leave-requests/{HUGE}", f"/leave-requests?cursor=2026-01-01_{HUGE}"]
)
def test_huge_numbers_are_refused(client, divya, path):
    assert client.get(path, headers=divya).status_code == 422


def test_nul_character_is_refused(apply):
    response = apply(reason="Family\x00function")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_broken_json_is_400(client, divya):
    headers = {**divya, "Content-Type": "application/json"}
    response = client.post("/leave-requests", content="{oops", headers=headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "BAD_REQUEST"


def test_wrong_method_uses_the_error_shape(client):
    response = client.put("/leave-requests")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_server_error_has_a_request_id(client, app):
    def broken():
        raise RuntimeError("broken")

    app.add_api_route("/broken", broken)
    assert client.get("/broken").headers["X-Request-ID"]


def test_manager_without_a_manager_cannot_apply(apply, latha):
    assert apply(headers=latha).status_code == 422


def test_example_secret_is_refused():
    with pytest.raises(ValidationError, match="change the example value"):
        Settings(
            _env_file=None,
            jwt_secret="change-me-to-a-long-random-value-of-32-plus-characters",
            demo_password="good-password",
            database_url="postgresql://localhost/x",
        )


def test_app_starts_and_stops_its_workers(app):
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
    assert not app.state.delivery.thread.is_alive()
    assert not app.state.listener.thread.is_alive()
