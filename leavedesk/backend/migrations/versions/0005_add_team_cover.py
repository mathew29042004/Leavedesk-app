"""add team cover"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.add_column(
        "departments",
        sa.Column("min_present", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_check_constraint("ck_departments_min_present", "departments", "min_present >= 0")
    # the demo departments: Engineering has 3 people, Finance 2
    op.execute("UPDATE departments SET min_present = 2 WHERE name = 'Engineering'")
    op.execute("UPDATE departments SET min_present = 1 WHERE name = 'Finance'")


def downgrade() -> None:
    op.drop_column("departments", "min_present")
