"""Revocable access and single-use recovery links."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        # Preserve this protection on downgrade, including pre-existing RLS.
        op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE chat_history ENABLE ROW LEVEL SECURITY")
    op.add_column("users", sa.Column("session_version", sa.Integer, nullable=False, server_default="0"))
    op.add_column("users", sa.Column("reset_digest", sa.String(64)))
    op.add_column("users", sa.Column("reset_until", sa.DateTime(timezone=True)))
    op.create_index("ix_users_reset_digest", "users", ["reset_digest"], unique=True)


def downgrade():
    op.drop_index("ix_users_reset_digest", table_name="users")
    with op.batch_alter_table("users") as batch:
        for column in ("reset_until", "reset_digest", "session_version"):
            batch.drop_column(column)
