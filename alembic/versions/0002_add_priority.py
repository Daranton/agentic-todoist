"""add priority

Revision ID: 0002_add_priority
Revises: 0001_initial_schema
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_priority"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable, so existing tasks simply have no priority.
    op.add_column("tasks", sa.Column("priority", sa.String(), nullable=True))


def downgrade() -> None:
    # Batch mode rebuilds the table, which works on any SQLite version.
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_column("priority")
