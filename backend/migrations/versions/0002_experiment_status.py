"""Experiment status, summary and error.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("experiments") as batch:
        batch.add_column(
            sa.Column("status", sa.String(length=20), nullable=False, server_default="created")
        )
        batch.add_column(sa.Column("summary", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("error", sa.Text(), nullable=True))
        batch.create_index(batch.f("ix_experiments_status"), ["status"])


def downgrade() -> None:
    with op.batch_alter_table("experiments") as batch:
        batch.drop_index(batch.f("ix_experiments_status"))
        batch.drop_column("error")
        batch.drop_column("summary")
        batch.drop_column("status")
