"""Learning material provenance, quiz results and flashcard scheduling."""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"

FIELDS = {"quizzes": "settings", "quiz_questions": "details",
          "quiz_attempts": "responses", "flashcards": "details", "study_notes": "details"}
COUNTS = ("right_count", "wrong_count", "interval_days")


def upgrade():
    for table, name in FIELDS.items():
        op.add_column(table, sa.Column(name, sa.JSON()))
    op.add_column("flashcards", sa.Column("deck_id", sa.Uuid()))
    op.add_column("flashcards", sa.Column("due_at", sa.DateTime(timezone=True)))
    for name in COUNTS:
        op.add_column("flashcards", sa.Column(name, sa.Integer(), nullable=False, server_default="0"))
    op.create_index("ix_flashcards_owner_deck", "flashcards", ["user_id", "deck_id"])


def downgrade():
    op.drop_index("ix_flashcards_owner_deck", table_name="flashcards")
    for name in (*COUNTS, "due_at", "deck_id"):
        op.drop_column("flashcards", name)
    for table, name in FIELDS.items():
        op.drop_column(table, name)
