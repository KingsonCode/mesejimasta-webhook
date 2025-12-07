# D:\PythonProjects\mesejimasta_app\mesejimasta_site\webhook\alembic\versions\0001_users_and_trials.py
import sqlalchemy as sa
from alembic import op
from sqlalchemy import text  # noqa: F401
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0001_users_and_trials"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # --- users ---
    if not insp.has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("email", sa.String(), nullable=False),
            sa.Column("full_name", sa.String()),
            sa.Column("phone", sa.String()),
            sa.Column("password_hash", sa.Text()),
            # FIX: tumetumia CURRENT_TIMESTAMP ambayo inakubalika na SQLite + Postgres
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
        )

    # ensure index on users(email)
    if insp.has_table("users"):
        existing_ix = {ix["name"] for ix in insp.get_indexes("users")}
        if "ix_users_email" not in existing_ix:
            op.create_index("ix_users_email", "users", ["email"], unique=True)

    # --- trials ---
    if not insp.has_table("trials"):
        op.create_table(
            "trials",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id"),
                nullable=False,
            ),
            sa.Column("quota", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("consumed", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(), nullable=False, server_default="active"),
            # FIX: badala ya now(), tumetumia CURRENT_TIMESTAMP kwa compatibility na SQLite
            sa.Column(
                "issued_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column("expires_at", sa.DateTime()),
            sa.Column("license_token", sa.Text(), unique=True),
        )

    # ensure index on trials(user_id)
    if insp.has_table("trials"):
        existing_ix = {ix["name"] for ix in insp.get_indexes("trials")}
        if "ix_trials_user_id" not in existing_ix:
            op.create_index("ix_trials_user_id", "trials", ["user_id"], unique=False)


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)

    # drop trials (and its index) if they exist
    if insp.has_table("trials"):
        existing_ix = {ix["name"] for ix in insp.get_indexes("trials")}
        if "ix_trials_user_id" in existing_ix:
            op.drop_index("ix_trials_user_id", table_name="trials")
        op.drop_table("trials")

    # drop users (and its index) if they exist
    if insp.has_table("users"):
        existing_ix = {ix["name"] for ix in insp.get_indexes("users")}
        if "ix_users_email" in existing_ix:
            op.drop_index("ix_users_email", table_name="users")
        op.drop_table("users")
