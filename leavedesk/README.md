# LeaveDesk

Employees apply for leave, managers approve or reject it, and everyone involved gets a notification.
Python, FastAPI, PostgreSQL and Angular.

| Document | About |
|---|---|
| [SPEC.md](SPEC.md) | leave rules (Day 1) |
| [API_SPEC.md](API_SPEC.md) | REST API (Day 2) |
| [SCHEMA.md](SCHEMA.md), [PERF.md](PERF.md) | database and query plans (Day 3) |
| [UI_SPEC.md](UI_SPEC.md) | screens (Day 4) |
| [AI_NOTES.md](AI_NOTES.md) | AI usage log |
| [DEPLOY.md](DEPLOY.md) | put it online with HTTPS |

## Run everything

You need Docker Desktop.

1. Copy `.env.example` to `.env` and change the passwords and the secret.
2. `docker compose up --build`
3. Open http://localhost:8080 (Swagger is at http://localhost:8000/docs).

Demo users, all `firstname@example.com` with the password `LEAVEDESK_DEMO_PASSWORD` from `.env`:

| Department (people who must be at work) | Manager | Team |
|---|---|---|
| Engineering (2) | latha | divya, joel |
| Finance (1) | arun | farah |
| Human Resources (2) | meera | nikhil, priya, sana |
| Sales (3) | vikram | ananya, rohan, kavya, imran |

New demo people are added at the next start, even to an existing database.

If you change the database passwords later, run `docker compose down -v` first. It deletes the data.

## Team cover

Each department says how many people must be at work every working day (Engineering 2 of 3, Finance 1 of 2 in
the demo). The Apply page warns when the chosen dates would leave too few, and approving is refused. Two managers
approving at the same moment cannot both take the last place: the database locks the department row.

## Holidays

Weekends and holidays are not counted as leave. With the app running, load the holidays of a year from Google's
public India calendar:

```
docker compose exec api python -m leavedesk.import_holidays 2027
```

Put the company's own days in `holidays/extra_holidays.txt` first. Running it again replaces that year.
Requests that already exist keep their days. The long weekend finder uses the same holidays.

## Backend

Python 3.12 or newer, from the `backend` folder:

```
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

| Command | What it does |
|---|---|
| `python -m leavedesk.demo` | Day 1 demo, no database |
| `python -m pytest` | all tests; needs `docker compose up -d db` |
| `ruff check .` and `ruff format --check .` | lint and formatting |
| `alembic upgrade head` | update the database |
| `uvicorn leavedesk.api.main:create_app --factory --reload --no-access-log` | run the API without Docker |
| `python perf.py` | measure the queries in PERF.md |

The tests make their own database, `leavedesk_test`.

## Frontend

Node 22.22, 24.15 or 26 and newer, from the `frontend` folder:

```
npm install
npm start                          # http://localhost:4200, needs the API on port 8000
```

| Command | What it does |
|---|---|
| `npm test` | unit tests |
| `npm run lint` and `npm run format:check` | ESLint and Prettier |
| `npx playwright install chromium` | once, before the first E2E run |
| `npm run e2e` | E2E tests; needs `docker compose up` |

Each E2E run uses one day of Divya's annual leave. For fresh data: `docker compose down -v`, then up again.

## Git workflow

Protect `main` on GitHub. Work on a feature branch, push it, open a pull request, and a teammate reviews and
merges it.
