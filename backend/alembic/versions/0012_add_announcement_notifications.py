"""add announcement notification type and reference constraints

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-17 18:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("chk_notification_type", "notifications", type_="check")
    op.create_check_constraint(
        "chk_notification_type",
        "notifications",
        "notification_type IN ('NEW_REQUEST', 'REQUEST_ACCEPTED', 'REQUEST_REJECTED', 'REQUEST_CANCELLED', 'REQUEST_EXPIRED', 'RELATIONSHIP_UPDATED', 'GOAL_ADDED', 'ACTIVITY_LOGGED', 'FEEDBACK_RECEIVED', 'NEW_MESSAGE', 'SESSION_PROPOSED', 'SESSION_UPDATED', 'SUPPORT_QUERY_UPDATED', 'ANNOUNCEMENT')",
    )
    op.drop_constraint("chk_notification_reference_type", "notifications", type_="check")
    op.create_check_constraint(
        "chk_notification_reference_type",
        "notifications",
        "reference_type IN ('REQUEST', 'RELATIONSHIP', 'SESSION', 'SUPPORT_QUERY', 'ANNOUNCEMENT')",
    )


def downgrade() -> None:
    op.drop_constraint("chk_notification_reference_type", "notifications", type_="check")
    op.create_check_constraint(
        "chk_notification_reference_type",
        "notifications",
        "reference_type IN ('REQUEST', 'RELATIONSHIP', 'SESSION', 'SUPPORT_QUERY')",
    )
    op.drop_constraint("chk_notification_type", "notifications", type_="check")
    op.create_check_constraint(
        "chk_notification_type",
        "notifications",
        "notification_type IN ('NEW_REQUEST', 'REQUEST_ACCEPTED', 'REQUEST_REJECTED', 'REQUEST_CANCELLED', 'REQUEST_EXPIRED', 'RELATIONSHIP_UPDATED', 'GOAL_ADDED', 'ACTIVITY_LOGGED', 'FEEDBACK_RECEIVED', 'NEW_MESSAGE', 'SESSION_PROPOSED', 'SESSION_UPDATED', 'SUPPORT_QUERY_UPDATED')",
    )
