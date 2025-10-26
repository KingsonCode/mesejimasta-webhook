"""backfill quota_remaining by plan

Revision ID: a5793a87761d
Revises: ffd1cced6767
Create Date: 2025-10-21
"""

from __future__ import annotations

import sqlalchemy as sa  # noqa: F401
from alembic import op

# revision identifiers, used by Alembic.
revision = "a5793a87761d"
down_revision = "ffd1cced6767"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Jaza quota_remaining kwa mipango; Enterprise ibaki NULL
    op.execute("""
        UPDATE licenses
        SET quota_remaining = CASE plan
          WHEN 'Trial' THEN 100
          WHEN 'Solo'  THEN 3000
          WHEN 'Biz'   THEN 10000
          WHEN 'Elite' THEN 30000
          ELSE quota_remaining
        END
        WHERE quota_remaining IS NULL;
    """)


def downgrade() -> None:
    # Rudisha NULL kwa mipango tulizogusa
    op.execute("""
        UPDATE licenses
        SET quota_remaining = NULL
        WHERE plan IN ('Trial','Solo','Biz','Elite');
    """)
