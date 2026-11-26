"""Measures the queries in PERF.md on 100,000 requests. Run: python perf.py

Uses its own database, leavedesk_perf, and drops it at the end.
"""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from leavedesk.settings import Settings

DB = "leavedesk_perf"

SEED = [
    "INSERT INTO tenants (name) VALUES ('Perf')",
    "INSERT INTO departments (tenant_id, name) VALUES (1, 'All')",
    """INSERT INTO leave_types (tenant_id, code, days_per_year)
       VALUES (1, 'ANNUAL', 24), (1, 'SICK', 12), (1, 'CASUAL', 10)""",
    """INSERT INTO employees (tenant_id, department_id, name, email, is_manager)
       SELECT 1, 1, 'Manager ' || n, 'm' || n || '@perf.dev', true
       FROM generate_series(1, 100) n""",
    """INSERT INTO employees (tenant_id, department_id, manager_id, name, email)
       SELECT 1, 1, 1 + n % 100, 'Person ' || md5(n::text), 'e' || n || '@perf.dev'
       FROM generate_series(1, 4900) n""",
    # employee 101 has a long history, 2,000 one day requests
    """INSERT INTO leave_requests (tenant_id, employee_id, leave_type_id, start_date, end_date,
           day_part, days, reason, status, version)
       SELECT 1, 101, 1, date '2018-01-01' + n, date '2018-01-01' + n, 'FULL', 1,
           'Personal work', 'APPROVED', 1
       FROM generate_series(1, 2000) n""",
    # everyone else has 20, and the last one is pending
    """INSERT INTO leave_requests (tenant_id, employee_id, leave_type_id, start_date, end_date,
           day_part, days, reason, status, version)
       SELECT 1, 102 + n % 4899, 1 + n % 3, date '2024-01-01' + (n / 4899) * 30 + n % 25,
           date '2024-01-01' + (n / 4899) * 30 + n % 25 + 1, 'FULL', 2, 'Personal work',
           CASE WHEN n / 4899 = 19 THEN 'PENDING' ELSE 'APPROVED' END, 1
       FROM generate_series(0, 97999) n""",
    "ANALYZE",
]

QUERIES = {
    "Pending queue of a manager": """
        SELECT * FROM leave_requests
        WHERE status = 'PENDING'
          AND employee_id IN (SELECT id FROM employees WHERE manager_id = 7)
        ORDER BY start_date, id LIMIT 20""",
    "History of an employee": """
        SELECT * FROM leave_requests WHERE employee_id = 2500
        ORDER BY start_date DESC, id DESC LIMIT 20""",
    # the same SQL the app sends for a search, with the text as a parameter
    "Employee name search": """
        SELECT id, name FROM employees WHERE name ILIKE '%' || :text || '%' ESCAPE '/'
        ORDER BY name LIMIT 20""",
}

PAGING = {
    "OFFSET": """
        SELECT * FROM leave_requests WHERE employee_id = 101
        ORDER BY start_date DESC, id DESC LIMIT 20 OFFSET 1900""",
    "Keyset": """
        SELECT * FROM leave_requests
        WHERE employee_id = 101 AND (start_date, id) < (date '2018-04-11', 101)
        ORDER BY start_date DESC, id DESC LIMIT 20""",
}


def show_plans(connection, title, queries):
    for name, query in queries.items():
        print(f"\n## {title}: {name}")
        values = {"text": "c4ca42"} if ":text" in query else {}
        connection.execute(text(query), values).all()  # warm the cache
        for row in connection.execute(text("EXPLAIN (ANALYZE, BUFFERS) " + query), values):
            print(row[0])


def main():
    url = make_url(Settings().migration_url.get_secret_value())
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {DB}"))

    perf_url = url.set(database=DB).render_as_string(hide_password=False)
    config = Config("alembic.ini")
    config.attributes["url"] = perf_url
    engine = create_engine(perf_url)

    command.upgrade(config, "0001")
    with engine.begin() as connection:
        for statement in SEED:
            connection.execute(text(statement))
        print("requests:", connection.scalar(text("SELECT count(*) FROM leave_requests")))
        print(
            "pending:",
            connection.scalar(text("SELECT count(*) FROM leave_requests WHERE status = 'PENDING'")),
        )
        show_plans(connection, "before", QUERIES)

    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("ANALYZE"))
        show_plans(connection, "after", QUERIES)
        show_plans(connection, "paging", PAGING)

    engine.dispose()
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE {DB}"))
    admin.dispose()


if __name__ == "__main__":
    main()
