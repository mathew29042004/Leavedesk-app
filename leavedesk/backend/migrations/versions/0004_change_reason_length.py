"""change reason length"""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.drop_constraint("ck_leave_requests_reason", "leave_requests")
    op.create_check_constraint(
        "ck_leave_requests_reason", "leave_requests", "length(reason) BETWEEN 3 AND 200"
    )


def downgrade() -> None:
    op.drop_constraint("ck_leave_requests_reason", "leave_requests")
    op.create_check_constraint(
        "ck_leave_requests_reason", "leave_requests", "length(reason) BETWEEN 5 AND 500"
    )
