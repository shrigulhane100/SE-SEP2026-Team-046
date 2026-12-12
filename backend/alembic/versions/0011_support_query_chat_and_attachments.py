"""add support query chat messages and attachment columns

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-11 15:46:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("support_queries", sa.Column("attachment_url", sa.String(length=500), nullable=True))
    op.add_column("support_queries", sa.Column("attachment_label", sa.String(length=255), nullable=True))
    op.create_table(
        "support_query_messages",
        sa.Column("message_id", sa.Integer(), primary_key=True),
        sa.Column("query_id", sa.Integer(), sa.ForeignKey("support_queries.query_id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_id", sa.Integer(), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("attachment_url", sa.String(length=500), nullable=True),
        sa.Column("attachment_label", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_support_query_messages_query_created",
        "support_query_messages",
        ["query_id", "created_at"],
    )
    op.execute(
        """
        INSERT INTO support_query_messages (query_id, sender_id, body, created_at)
        SELECT query_id, COALESCE(handled_by, user_id), admin_response, COALESCE(updated_at, created_at)
        FROM support_queries
        WHERE admin_response IS NOT NULL AND btrim(admin_response) <> ''
        """
    )


def downgrade() -> None:
    op.drop_index("ix_support_query_messages_query_created", table_name="support_query_messages")
    op.drop_table("support_query_messages")
    op.drop_column("support_queries", "attachment_label")
    op.drop_column("support_queries", "attachment_url")
