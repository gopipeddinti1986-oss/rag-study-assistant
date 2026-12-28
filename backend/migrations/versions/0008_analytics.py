"""Record dated reviews and mark new imports without guessing historical dates."""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
TABLES = ("documents", "conversations", "messages", "quiz_attempts", "card_reviews", "study_notes")


def upgrade():
    op.add_column("messages", sa.Column("imported", sa.Boolean(), nullable=False, server_default="0"))
    op.create_index("ix_card_owner_id", "flashcards", ["user_id", "id"], unique=True)
    op.create_table(
        "card_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("card_id", sa.Uuid(), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id", "card_id"], ["flashcards.user_id", "flashcards.id"],
                                ondelete="CASCADE"),
    )
    op.create_index("ix_card_reviews_user_id", "card_reviews", ["user_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE card_reviews ENABLE ROW LEVEL SECURITY")
    for table in TABLES:
        op.create_index(f"ix_{table}_activity", table, ["user_id", "created_at", "id"])


def downgrade():
    for table in TABLES:
        op.drop_index(f"ix_{table}_activity", table_name=table)
    op.drop_table("card_reviews")
    op.drop_index("ix_card_owner_id", table_name="flashcards")
    op.drop_column("messages", "imported")
