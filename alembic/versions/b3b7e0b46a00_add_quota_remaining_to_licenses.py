"""add quota_remaining to licenses

Revision ID: b3b7e0b46a00
Revises: 0001_users_and_trials
Create Date: 2025-10-21 00:32:37.102719
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "b3b7e0b46a00"
down_revision = "0001_users_and_trials"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    If 'licenses' doesn't exist, create it with quota_remaining.
    Otherwise, just add the column.
    """
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("licenses"):
        op.create_table(
            "licenses",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("token", sa.String(length=512), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("plan", sa.String(length=32), nullable=False),
            sa.Column("quota_remaining", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.UniqueConstraint("token", name="uq_licenses_token"),
        )
        # indexes
        op.create_index("ix_licenses_token", "licenses", ["token"], unique=False)
        op.create_index("ix_licenses_user_id", "licenses", ["user_id"], unique=False)
    else:
        # table exists: just add the new column if missing
        cols = {c["name"] for c in insp.get_columns("licenses")}
        if "quota_remaining" not in cols:
            op.add_column("licenses", sa.Column("quota_remaining", sa.Integer(), nullable=True))


def downgrade() -> None:
    """
    If we created the table in upgrade (i.e., it didn't exist), drop it.
    Otherwise, just drop the added column.
    """
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if insp.has_table("licenses"):
        cols = {c["name"] for c in insp.get_columns("licenses")}
        # Heuristic: kama table ilikuwa haipo wakati wa upgrade, tuliunda na ina columns hizi
        required = {"id", "token", "user_id", "plan", "quota_remaining", "created_at"}
        if required.issubset(cols):
            # Drop only the column if you prefer to keep the table on downgrade.
            # Lakini hapa tuta-drop column tu (safe default).
            if "quota_remaining" in cols:
                op.drop_column("licenses", "quota_remaining")
        else:
            # If somehow detection fails, fallback to dropping the column only
            if "quota_remaining" in cols:
                op.drop_column("licenses", "quota_remaining")
