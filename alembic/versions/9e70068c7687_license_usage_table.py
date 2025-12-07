# mesejimasta_site/webhook/alembic/versions/9e70068c7687_license_usage_table.py
"""license_usage table

Revision ID: 9e70068c7687
Revises: 43cfae0a777f
Create Date: 2025-10-23 22:30:46.312130
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "9e70068c7687"
down_revision = "43cfae0a777f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Apply migration."""
    bind = op.get_bind()
    dialect = bind.dialect.name
    insp = sa.inspect(bind)

    # 1) Create table only if it doesn't already exist
    if not insp.has_table("license_usage"):
        op.create_table(
            "license_usage",
            sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
            sa.Column("license_token", sa.Text, nullable=False),
            sa.Column("month_key", sa.String(length=7), nullable=False),  # "YYYY-MM"
            sa.Column(
                "sent_count",
                sa.Integer,
                nullable=False,
                server_default=sa.text("0"),
            ),
        )

    # 2) Unique constraint
    #    SQLite haina ALTER ADD CONSTRAINT; tumeiruka huko.
    if dialect != "sqlite":
        op.create_unique_constraint(
            "uq_license_usage_token_month",
            "license_usage",
            ["license_token", "month_key"],
        )


def downgrade() -> None:
    """Revert migration."""
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect != "sqlite":
        op.drop_constraint(
            "uq_license_usage_token_month",
            "license_usage",
            type_="unique",
        )

    op.drop_table("license_usage")
