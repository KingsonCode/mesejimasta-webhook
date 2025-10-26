"""drop extra non-unique index ix_licenses_token

Revision ID: ffd1cced6767
Revises: b3b7e0b46a00
Create Date: 2025-10-21
"""

from __future__ import annotations

import sqlalchemy as sa  # noqa: F401
from alembic import op

# revision identifiers, used by Alembic.
revision = "ffd1cced6767"
down_revision = "b3b7e0b46a00"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Ondoa index ya ziada (non-unique) — uniqueness tayari ipo kupitia uq_licenses_token
    op.drop_index("ix_licenses_token", table_name="licenses")


def downgrade() -> None:
    # Rejesha index ya zamani iwapo tutarudi nyuma
    op.create_index("ix_licenses_token", "licenses", ["token"], unique=False)
