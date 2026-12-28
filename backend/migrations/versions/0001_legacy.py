"""Original schema. Existing installations require a verified baseline stamp."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    op.create_table("users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("email", sa.String, nullable=False),
        sa.Column("hashed_password", sa.String, nullable=False),
        sa.Column("created_at", sa.DateTime))
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table("chat_history",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_email", sa.String, sa.ForeignKey("users.email"), nullable=False),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("answer", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime))
    op.create_index("ix_chat_history_id", "chat_history", ["id"])
    op.create_index("ix_chat_history_user_email", "chat_history", ["user_email"])


def downgrade():
    op.drop_table("chat_history")
    op.drop_table("users")
