from datetime import date
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from leavedesk.api.deps import get_delivery
from leavedesk.api.main import create_app
from leavedesk.import_holidays import save_holidays
from leavedesk.settings import Settings

PASSWORD = "test-password"


@pytest.fixture
def settings(urls, clean_db):
    return Settings(
        _env_file=None, jwt_secret="t" * 40, demo_password=PASSWORD, database_url=urls[0]
    )


@pytest.fixture
def app(settings):
    app = create_app(settings)
    app.state.today = lambda: date(2026, 6, 1)
    yield app
    app.state.engine.dispose()


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def login(client):
    def do_login(name):
        data = {"email": f"{name}@example.com", "password": PASSWORD}
        token = client.post("/auth/login", json=data).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return do_login


@pytest.fixture
def divya(login):
    return login("divya")


@pytest.fixture
def latha(login):
    return login("latha")


@pytest.fixture
def arun(login):
    return login("arun")


@pytest.fixture
def apply(client, divya):
    def do_apply(start="2026-06-10", end=None, headers=None, **extra):
        data = {
            "leave_type": "ANNUAL",
            "start_date": start,
            "end_date": end or start,
            "reason": "Family function",
        }
        data.update(extra)
        return client.post("/leave-requests", json=data, headers=headers or divya)

    return do_apply


@pytest.fixture
def mock_delivery(app):
    delivery = MagicMock(spec=["send"])
    delivery.send = MagicMock()
    app.dependency_overrides[get_delivery] = lambda: delivery
    return delivery


@pytest.fixture
def save(app, migrator_engine):
    def do_save(holidays):
        with Session(migrator_engine) as session, session.begin():
            save_holidays(session, app.state.tenant_id, 2026, holidays)

    return do_save
