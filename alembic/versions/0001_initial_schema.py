"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-03-13

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("title", sa.String(), index=True),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("completed", sa.Boolean(), default=False),
        sa.Column("due_date", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("tasks")
