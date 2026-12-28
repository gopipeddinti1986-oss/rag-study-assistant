"""Persist thread scope, optimistic revision and verified message citations."""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"


def upgrade():
    op.add_column("conversations", sa.Column("document_id", sa.Uuid()))
    op.add_column("conversations", sa.Column("revision", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("conversations", sa.Column("history_from", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("conversations", sa.Column("updated_at", sa.DateTime(timezone=True)))
    op.add_column("messages", sa.Column("citations", sa.JSON()))


def downgrade():
    op.drop_column("messages", "citations")
    for name in ("updated_at", "history_from", "revision", "document_id"):
        op.drop_column("conversations", name)
