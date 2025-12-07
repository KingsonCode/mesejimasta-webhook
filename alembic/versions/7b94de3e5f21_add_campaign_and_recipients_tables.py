"""add campaigns and campaign_recipients tables

Revision ID: 7b94de3e5f21
Revises: 092171e4fc1a
Create Date: 2025-12-07 22:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
import sqlalchemy.exc as sa_exc
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "7b94de3e5f21"
down_revision = "092171e4fc1a"
branch_labels = None
depends_on = None


def _has_table(bind, table: str) -> bool:
    insp = sa.inspect(bind)
    try:
        return insp.has_table(table)
    except sa_exc.SQLAlchemyError:
        return False


def upgrade() -> None:
    bind = op.get_bind()

    # ------------------------------------------------------------------
    # 1) campaigns
    # ------------------------------------------------------------------
    if not _has_table(bind, "campaigns"):
        op.create_table(
            "campaigns",
            # NOTE: kwa SQLite hii itakuwa TEXT; kwa Postgres ni UUID
            sa.Column("id", sa.String(length=32), primary_key=True),
            sa.Column(
                "tenant_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("tenants.id"),
                nullable=False,
            ),
            sa.Column(
                "sender_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sender_profiles.id"),
                nullable=False,
            ),
            sa.Column("name", sa.String(), nullable=False),
            sa.Column("message_template_name", sa.String(), nullable=True),
            sa.Column(
                "message_body",
                sa.Text(),
                nullable=False,
                server_default="",
            ),
            sa.Column(
                "status",
                sa.String(),
                nullable=False,
                server_default="DRAFT",
            ),
            sa.Column("scheduled_at", sa.DateTime(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )

        # optional index by tenant/status for future queries
        op.create_index(
            "ix_campaigns_tenant_status",
            "campaigns",
            ["tenant_id", "status"],
            unique=False,
        )

    # ------------------------------------------------------------------
    # 2) campaign_recipients
    # ------------------------------------------------------------------
    if not _has_table(bind, "campaign_recipients"):
        op.create_table(
            "campaign_recipients",
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            sa.Column(
                "campaign_id",
                sa.String(length=32),
                sa.ForeignKey("campaigns.id"),
                nullable=False,
            ),
            sa.Column("raw_phone", sa.String(), nullable=False),
            sa.Column("normalized_phone", sa.String(), nullable=True),
            sa.Column(
                "validation_status",
                sa.String(),
                nullable=False,
                server_default="PENDING",
            ),
            sa.Column("validation_error_code", sa.String(), nullable=True),
            sa.Column("is_whatsapp_user", sa.Boolean(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )

        op.create_index(
            "ix_campaign_recipients_campaign",
            "campaign_recipients",
            ["campaign_id"],
            unique=False,
        )
        op.create_index(
            "ix_campaign_recipients_norm_phone",
            "campaign_recipients",
            ["campaign_id", "normalized_phone"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()

    # drop children first
    if _has_table(bind, "campaign_recipients"):
        op.drop_index(
            "ix_campaign_recipients_norm_phone",
            table_name="campaign_recipients",
        )
        op.drop_index(
            "ix_campaign_recipients_campaign",
            table_name="campaign_recipients",
        )
        op.drop_table("campaign_recipients")

    if _has_table(bind, "campaigns"):
        op.drop_index("ix_campaigns_tenant_status", table_name="campaigns")
        op.drop_table("campaigns")
