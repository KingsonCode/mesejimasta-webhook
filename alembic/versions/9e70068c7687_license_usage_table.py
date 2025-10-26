# alembic/versions/9e70068c7687_license_usage_table.py
"""license_usage table

Revision ID: 9e70068c7687
Revises: 43cfae0a777f
Create Date: 2025-10-23 22:30:46.312130
"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "9e70068c7687"
down_revision = "43cfae0a777f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Apply migration."""
    op.create_table(
        "license_usage",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("license_token", sa.Text, nullable=False),
        sa.Column("month_key", sa.String(length=7), nullable=False),  # "YYYY-MM"
        sa.Column("sent_count", sa.Integer, nullable=False, server_default=sa.text("0")),
    )
    op.create_unique_constraint(
        "uq_license_usage_token_month",
        "license_usage",
        ["license_token", "month_key"],
    )


def downgrade() -> None:
    """Revert migration."""
    op.drop_constraint("uq_license_usage_token_month", "license_usage", type_="unique")
    op.drop_table("license_usage")
