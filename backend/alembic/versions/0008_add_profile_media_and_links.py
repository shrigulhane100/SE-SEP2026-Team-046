"""add profile pictures, resumes, and link attachments

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06 15:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("avatar_url", sa.String(length=500), nullable=True))
    op.add_column("student_profiles", sa.Column("resume_url", sa.String(length=500), nullable=True))
    op.add_column("student_profiles", sa.Column("resume_filename", sa.String(length=255), nullable=True))
    op.add_column(
        "student_profiles",
        sa.Column("links", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=True),
    )
    op.add_column("mentor_profiles", sa.Column("resume_url", sa.String(length=500), nullable=True))
    op.add_column("mentor_profiles", sa.Column("resume_filename", sa.String(length=255), nullable=True))
    op.add_column(
        "mentor_profiles",
        sa.Column("links", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=True),
    )
    op.create_table(
        "uploaded_files",
        sa.Column("file_id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_uploaded_files_user_kind", "uploaded_files", ["user_id", "kind"])


def downgrade() -> None:
    op.drop_index("ix_uploaded_files_user_kind", table_name="uploaded_files")
    op.drop_table("uploaded_files")
    op.drop_column("mentor_profiles", "links")
    op.drop_column("mentor_profiles", "resume_filename")
    op.drop_column("mentor_profiles", "resume_url")
    op.drop_column("student_profiles", "links")
    op.drop_column("student_profiles", "resume_filename")
    op.drop_column("student_profiles", "resume_url")
    op.drop_column("users", "avatar_url")
