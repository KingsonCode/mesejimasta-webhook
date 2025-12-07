"""unify license quotas (add quota_total/quota_used; migrate quota_remaining)

Revision ID: 43cfae0a777f
Revises: a5793a87761d
Create Date: 2025-10-23 19:54:05.032760
"""

from __future__ import annotations

import sqlalchemy as sa
import sqlalchemy.exc as sa_exc
from alembic import op

# revision identifiers, used by Alembic.
revision = "43cfae0a777f"
down_revision = "a5793a87761d"
branch_labels = None
depends_on = None


def _has_column(bind, table: str, column: str) -> bool:
    insp = sa.inspect(bind)
    try:
        cols = [c["name"] for c in insp.get_columns(table)]
    except sa_exc.SQLAlchemyError:
        return False
    return column in cols


def upgrade() -> None:
    """Apply migration."""
    bind = op.get_bind()
    dialect = bind.dialect.name

    # 1) Add new columns (only if missing)
    if not _has_column(bind, "licenses", "quota_total"):
        op.add_column(
            "licenses",
            sa.Column("quota_total", sa.Integer(), nullable=False, server_default="0"),
        )
    if not _has_column(bind, "licenses", "quota_used"):
        op.add_column(
            "licenses",
            sa.Column("quota_used", sa.Integer(), nullable=False, server_default="0"),
        )

    # 2) Migrate data from old column if it exists
    if _has_column(bind, "licenses", "quota_remaining"):
        bind.execute(
            sa.text(
                """
                UPDATE licenses
                SET quota_total = COALESCE(quota_remaining, 0),
                    quota_used  = CASE WHEN quota_remaining IS NULL THEN quota_used ELSE 0 END
                """
            )
        )

        # 3) Drop old column (SQLite needs batch mode)
        if dialect == "sqlite":
            with op.batch_alter_table("licenses") as batch_op:
                batch_op.drop_column("quota_remaining")
        else:
            op.drop_column("licenses", "quota_remaining")

    # 4) Remove server_default after data migration (if columns exist)
    #    NOTE: SQLite haina ALTER COLUMN DROP DEFAULT, kwa hiyo ziruke huko.
    if dialect != "sqlite":
        if _has_column(bind, "licenses", "quota_total"):
            op.alter_column(
                table_name="licenses",
                column_name="quota_total",
                server_default=None,
            )
        if _has_column(bind, "licenses", "quota_used"):
            op.alter_column(
                table_name="licenses",
                column_name="quota_used",
                server_default=None,
            )


def downgrade() -> None:
    """Revert migration."""
    bind = op.get_bind()
    dialect = bind.dialect.name

    # 1) Recreate old column if missing
    if not _has_column(bind, "licenses", "quota_remaining"):
        op.add_column(
            "licenses",
            sa.Column("quota_remaining", sa.Integer(), nullable=True),
        )

    # 2) Backfill from new columns (only if both exist)
    if _has_column(bind, "licenses", "quota_total") and _has_column(bind, "licenses", "quota_used"):
        bind.execute(
            sa.text(
                """
                UPDATE licenses
                SET quota_remaining = CASE
                    WHEN quota_total >= quota_used THEN (quota_total - quota_used)
                    ELSE 0
                END
                """
            )
        )

    # 3) Drop new columns (SQLite needs batch mode)
    if _has_column(bind, "licenses", "quota_used") or _has_column(bind, "licenses", "quota_total"):
        if dialect == "sqlite":
            with op.batch_alter_table("licenses") as batch_op:
                if _has_column(bind, "licenses", "quota_used"):
                    batch_op.drop_column("quota_used")
                if _has_column(bind, "licenses", "quota_total"):
                    batch_op.drop_column("quota_total")
        else:
            if _has_column(bind, "licenses", "quota_used"):
                op.drop_column("licenses", "quota_used")
            if _has_column(bind, "licenses", "quota_total"):
                op.drop_column("quota_total")  # type: ignore
