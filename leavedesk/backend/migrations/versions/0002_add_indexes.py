"""add indexes"""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("""
        CREATE INDEX ix_leave_requests_pending ON leave_requests (employee_id, start_date, id)
        WHERE status = 'PENDING'
    """)
    op.execute("""
        CREATE INDEX ix_leave_requests_history
        ON leave_requests (employee_id, start_date DESC, id DESC)
    """)
    op.execute("CREATE INDEX ix_employees_name ON employees USING gin (name gin_trgm_ops)")


def downgrade() -> None:
    op.execute("DROP INDEX ix_employees_name")
    op.execute("DROP INDEX ix_leave_requests_history")
    op.execute("DROP INDEX ix_leave_requests_pending")
