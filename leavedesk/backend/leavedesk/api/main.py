import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from leavedesk.api.errors import add_error_handlers
from leavedesk.api.middleware import add_request_logging
from leavedesk.api.routes import auth, leave, notifications, planning
from leavedesk.api.stream import Broker
from leavedesk.db.listener import Listener
from leavedesk.db.outbox import OutboxWorker
from leavedesk.domain.notifications import EmailNotifier
from leavedesk.seed import find_tenant_id, seed_demo
from leavedesk.settings import Settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    state = app.state
    state.listener.start(asyncio.get_running_loop())
    state.delivery.start(state.settings.outbox_seconds)
    yield
    state.delivery.stop()
    state.listener.stop()
    state.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(message)s")

    # "demo" is a public server with the demo people, for example for a portfolio link
    is_demo = settings.environment in ("dev", "demo")
    docs_url = "/docs" if is_demo else None
    app = FastAPI(title="LeaveDesk API", docs_url=docs_url, redoc_url=None, lifespan=lifespan)

    database_url = settings.database_url.get_secret_value()
    app.state.settings = settings
    app.state.today = date.today
    app.state.broker = Broker()
    app.state.engine = create_engine(database_url, pool_pre_ping=True, echo=settings.database_echo)
    app.state.sessions = sessionmaker(app.state.engine)
    app.state.delivery = OutboxWorker(app.state.sessions, EmailNotifier())
    app.state.listener = Listener(database_url, app.state.broker)

    with app.state.sessions.begin() as session:
        if is_demo:
            seed_demo(session, settings.tenant_name, settings.demo_password.get_secret_value())
        app.state.tenant_id = find_tenant_id(session, settings.tenant_name)

    add_request_logging(app)
    add_error_handlers(app)
    app.include_router(auth.router)
    app.include_router(leave.router)
    app.include_router(planning.router)
    app.include_router(notifications.router)

    @app.get("/health", tags=["health"])
    def health():
        return {"status": "ok"}

    return app
