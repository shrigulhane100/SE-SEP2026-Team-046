"""add email verification, google calendar, chat messages, sessions, shortlists, and support queries

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-10 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("email_verification_code_hash", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "email_verification_expires_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    op.add_column(
        "users",
        sa.Column("password_reset_token_hash", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "password_reset_expires_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    op.add_column(
        "users",
        sa.Column("google_calendar_refresh_token", sa.Text(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("google_calendar_email", sa.String(length=320), nullable=True),
    )

    op.add_column(
        "mentor_profiles",
        sa.Column(
            "preferred_modes",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
    )
    op.add_column(
        "mentor_profiles",
        sa.Column(
            "availability_slots",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )

    op.drop_constraint("chk_notification_type", "notifications", type_="check")
    op.alter_column(
        "notifications",
        "notification_type",
        existing_type=sa.String(length=20),
        type_=sa.String(length=50),
        existing_nullable=False,
    )
    op.create_check_constraint(
        "chk_notification_type",
        "notifications",
        "notification_type IN ('NEW_REQUEST', 'REQUEST_ACCEPTED', 'REQUEST_REJECTED', 'REQUEST_CANCELLED', 'REQUEST_EXPIRED', 'RELATIONSHIP_UPDATED', 'GOAL_ADDED', 'ACTIVITY_LOGGED', 'FEEDBACK_RECEIVED', 'NEW_MESSAGE', 'SESSION_PROPOSED', 'SESSION_UPDATED', 'SUPPORT_QUERY_UPDATED')",
    )
    op.drop_constraint("chk_notification_reference_type", "notifications", type_="check")
    op.alter_column(
        "notifications",
        "reference_type",
        existing_type=sa.String(length=12),
        type_=sa.String(length=50),
        existing_nullable=False,
    )
    op.create_check_constraint(
        "chk_notification_reference_type",
        "notifications",
        "reference_type IN ('REQUEST', 'RELATIONSHIP', 'SESSION', 'SUPPORT_QUERY')",
    )

    op.create_table(
        "relationship_messages",
        sa.Column("message_id", sa.Integer(), primary_key=True),
        sa.Column(
            "relationship_id",
            sa.Integer(),
            sa.ForeignKey("mentoring_relationships.relationship_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sender_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("attachment_url", sa.String(length=500), nullable=True),
        sa.Column("attachment_label", sa.String(length=120), nullable=True),
        sa.Column(
            "is_read", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_relationship_messages_rel_created",
        "relationship_messages",
        ["relationship_id", "created_at"],
    )

    op.create_table(
        "mentoring_sessions",
        sa.Column("session_id", sa.Integer(), primary_key=True),
        sa.Column(
            "relationship_id",
            sa.Integer(),
            sa.ForeignKey("mentoring_relationships.relationship_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "proposed_by", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False
        ),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("agenda", sa.Text(), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("mode", sa.String(length=20), server_default="VIDEO", nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("meeting_url", sa.String(length=500), nullable=True),
        sa.Column("google_event_id", sa.String(length=255), nullable=True),
        sa.Column(
            "status", sa.String(length=30), server_default="PROPOSED", nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mode IN ('VIDEO', 'CALL', 'CHAT')", name="chk_session_mode"
        ),
        sa.CheckConstraint(
            "status IN ('PROPOSED', 'CONFIRMED', 'RESCHEDULE_REQUESTED', 'CANCELLED', 'COMPLETED')",
            name="chk_session_status",
        ),
        sa.CheckConstraint("ends_at > starts_at", name="chk_session_time_order"),
    )
    op.create_index(
        "ix_mentoring_sessions_rel_starts",
        "mentoring_sessions",
        ["relationship_id", "starts_at"],
    )

    op.create_table(
        "support_queries",
        sa.Column("query_id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "relationship_id",
            sa.Integer(),
            sa.ForeignKey("mentoring_relationships.relationship_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "category", sa.String(length=40), server_default="OTHER", nullable=False
        ),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("page_url", sa.String(length=255), nullable=True),
        sa.Column(
            "status", sa.String(length=20), server_default="OPEN", nullable=False
        ),
        sa.Column("admin_response", sa.Text(), nullable=True),
        sa.Column(
            "handled_by", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "category IN ('BUG', 'ACCOUNT', 'SCHEDULING', 'FEEDBACK', 'OTHER')",
            name="chk_support_query_category",
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'IN_REVIEW', 'RESOLVED', 'CLOSED')",
            name="chk_support_query_status",
        ),
    )
    op.create_index(
        "ix_support_queries_status_created",
        "support_queries",
        ["status", "created_at"],
    )

    op.create_table(
        "student_shortlists",
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "mentor_id",
            sa.Integer(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("note", sa.String(length=300), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("student_shortlists")
    op.drop_index("ix_support_queries_status_created", table_name="support_queries")
    op.drop_table("support_queries")
    op.drop_index("ix_mentoring_sessions_rel_starts", table_name="mentoring_sessions")
    op.drop_table("mentoring_sessions")
    op.drop_index("ix_relationship_messages_rel_created", table_name="relationship_messages")
    op.drop_table("relationship_messages")

    op.drop_constraint("chk_notification_reference_type", "notifications", type_="check")
    op.create_check_constraint(
        "chk_notification_reference_type",
        "notifications",
        "reference_type IN ('REQUEST', 'RELATIONSHIP')",
    )
    op.drop_constraint("chk_notification_type", "notifications", type_="check")
    op.create_check_constraint(
        "chk_notification_type",
        "notifications",
        "notification_type IN ('NEW_REQUEST', 'REQUEST_ACCEPTED', 'REQUEST_REJECTED', 'REQUEST_CANCELLED', 'REQUEST_EXPIRED', 'RELATIONSHIP_UPDATED', 'GOAL_ADDED', 'ACTIVITY_LOGGED', 'FEEDBACK_RECEIVED')",
    )

    op.drop_column("mentor_profiles", "availability_slots")
    op.drop_column("mentor_profiles", "preferred_modes")

    op.drop_column("users", "google_calendar_email")
    op.drop_column("users", "google_calendar_refresh_token")
    op.drop_column("users", "password_reset_expires_at")
    op.drop_column("users", "password_reset_token_hash")
    op.drop_column("users", "email_verification_expires_at")
    op.drop_column("users", "email_verification_code_hash")
    op.drop_column("users", "email_verified")
