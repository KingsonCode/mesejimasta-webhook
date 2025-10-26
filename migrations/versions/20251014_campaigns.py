# mesejimasta_site/webhook/migrations/versions/20251014_campaigns.py
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM, JSONB

revision = "campaigns_20251014"
down_revision = None  # au weka ya mwisho kwako


def upgrade():
    op.create_table(
        "campaigns",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("tenant_id", sa.String(36), nullable=False, index=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, default="queued", index=True),
        sa.Column("source_file_key", sa.String(300), nullable=True),
        sa.Column("columns_map", JSONB, nullable=True),  # {"phone":"Phone","name":"Full Name"}
        sa.Column("template_id", sa.String(40), nullable=True),
        sa.Column("created_by", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), index=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    status_enum = ENUM(
        "queued", "sending", "paused", "completed", "failed", name="campaign_item_status", create_type=False
    )
    status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "campaign_items",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("campaign_id", sa.String(26), sa.ForeignKey("campaigns.id", ondelete="CASCADE"), index=True),
        sa.Column("phone", sa.String(30), index=True),
        sa.Column("payload", JSONB, nullable=True),  # row data after mapping
        sa.Column("message", sa.Text, nullable=True),  # after template render
        sa.Column("status", status_enum, nullable=False, server_default="queued", index=True),
        sa.Column("provider_message_id", sa.String(120)),
        sa.Column("error_code", sa.String(40)),
        sa.Column("error_message", sa.Text),
        sa.Column("attempts", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("campaign_items")
    op.drop_table("campaigns")
    op.execute("DROP TYPE IF EXISTS campaign_item_status")
