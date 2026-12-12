"""widen notification enum varchar columns for new event and reference types

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-10 18:35:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "notifications",
        "notification_type",
        existing_type=sa.String(length=50),
        type_=sa.String(length=50),
        existing_nullable=False,
    )
    op.alter_column(
        "notifications",
        "reference_type",
        existing_type=sa.String(length=50),
        type_=sa.String(length=50),
        existing_nullable=False,
    )


def downgrade() -> None:
    pass
