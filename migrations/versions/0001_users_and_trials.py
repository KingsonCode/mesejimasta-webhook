"""Initial users & trials

Revision ID: 0001_users_and_trials
Revises:
Create Date: 2025-10-12 00:00:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_users_and_trials"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # users
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("phone", sa.String(length=50), nullable=False, server_default=""),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # trials
    op.create_table(
        "trials",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quota", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("consumed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("issued_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("license_token", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_trials_user_id", "trials", ["user_id"])
    op.create_index("ix_trials_license_token", "trials", ["license_token"])


def downgrade() -> None:
    op.drop_index("ix_trials_license_token", table_name="trials")
    op.drop_index("ix_trials_user_id", table_name="trials")
    op.drop_table("trials")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
