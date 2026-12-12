"""add reports for unsuitable advice

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-26 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql  # noqa: F401

from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("settings", sa.dialects.postgresql.JSONB(), server_default=sa.text("'{}'::jsonb")))
    op.create_table(
        "reports",
        sa.Column("report_id", sa.Integer(), primary_key=True),
        sa.Column("relationship_id", sa.Integer(), sa.ForeignKey("mentoring_relationships.relationship_id"), nullable=False),
        sa.Column("reported_by", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), server_default="OPEN", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('OPEN', 'REVIEWED')", name="chk_reports_status"),
    )
    op.create_index("ix_reports_status", "reports", ["status"])


def downgrade() -> None:
    op.drop_column("users", "settings")
    op.drop_index("ix_reports_status", table_name="reports")
    op.drop_table("reports")
