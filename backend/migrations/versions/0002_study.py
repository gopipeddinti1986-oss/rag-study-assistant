"""Study metadata and UTC timestamps. Existing naive dates represent UTC."""
from alembic import op
from sqlalchemy import (
    CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, Integer, String, Text, UniqueConstraint, Uuid, func,
)

revision = "0002"
down_revision = "0001"


def parent_fk(column, table):
    return ForeignKeyConstraint(
        ["user_id", column], [f"{table}.user_id", f"{table}.id"], ondelete="CASCADE"
    )


def timestamps(up):
    for table in ("users", "chat_history"):
        if up:
            op.execute(f"UPDATE {table} SET created_at=CURRENT_TIMESTAMP WHERE created_at IS NULL")
        with op.batch_alter_table(table) as batch:
            batch.alter_column("created_at", existing_type=DateTime(timezone=not up),
                               type_=DateTime(timezone=up), nullable=not up,
                               server_default=func.now() if up else None,
                               postgresql_using="created_at AT TIME ZONE 'UTC'")


def upgrade():
    timestamps(True)
    op.create_index("ix_history_owner_time", "chat_history", ["user_email", "created_at", "id"])
    op.create_table("documents",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("filename", String(255), nullable=False),
        Column("object_key", String(512), unique=True, nullable=False),
        Column("page_count", Integer, nullable=False),
        UniqueConstraint("user_id", "id"),
        UniqueConstraint("user_id", "filename"),
        CheckConstraint("page_count > 0"),
    )
    op.create_index("ix_documents_user_id", "documents", ["user_id"])
    op.create_table("document_chunks",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("document_id", Uuid, nullable=False),
        Column("position", Integer, nullable=False),
        Column("page", Integer, nullable=False),
        Column("vector_key", String(256), nullable=False),
        parent_fk("document_id", "documents"),
        UniqueConstraint("document_id", "position"),
        CheckConstraint("position >= 0 AND page > 0"),
    )
    op.create_index("ix_document_chunks_user_id", "document_chunks", ["user_id"])
    op.create_table("conversations",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("title", String(255), nullable=False),
        UniqueConstraint("user_id", "id"),
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
    op.create_table("messages",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("conversation_id", Uuid, nullable=False),
        Column("position", Integer, nullable=False),
        Column("role", String(16), nullable=False),
        Column("content", Text, nullable=False),
        parent_fk("conversation_id", "conversations"),
        UniqueConstraint("conversation_id", "position"),
        CheckConstraint("position >= 0 AND role IN ('user','assistant','system')"),
    )
    op.create_index("ix_messages_user_id", "messages", ["user_id"])
    op.create_table("quizzes",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("title", String(255), nullable=False),
        UniqueConstraint("user_id", "id"),
    )
    op.create_index("ix_quizzes_user_id", "quizzes", ["user_id"])
    op.create_table("quiz_questions",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("quiz_id", Uuid, nullable=False),
        Column("position", Integer, nullable=False),
        Column("question", Text, nullable=False),
        Column("answer", Text, nullable=False),
        parent_fk("quiz_id", "quizzes"),
        UniqueConstraint("quiz_id", "position"),
        CheckConstraint("position >= 0"),
    )
    op.create_index("ix_quiz_questions_user_id", "quiz_questions", ["user_id"])
    op.create_table("quiz_attempts",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("quiz_id", Uuid, nullable=False),
        Column("score", Integer, nullable=False),
        Column("total", Integer, nullable=False),
        parent_fk("quiz_id", "quizzes"),
        Index("ix_attempt_quiz_time", "quiz_id", "created_at"),
        CheckConstraint("total > 0 AND score BETWEEN 0 AND total"),
    )
    op.create_index("ix_quiz_attempts_user_id", "quiz_attempts", ["user_id"])
    op.create_table("flashcards",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("front", Text, nullable=False),
        Column("back", Text, nullable=False),
    )
    op.create_index("ix_flashcards_user_id", "flashcards", ["user_id"])
    op.create_table("study_notes",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("title", String(255), nullable=False),
        Column("body", Text, nullable=False),
    )
    op.create_index("ix_study_notes_user_id", "study_notes", ["user_id"])
    op.create_table("user_progress",
        Column("id", Uuid, primary_key=True),
        Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Column("topic", String(255), nullable=False),
        Column("percent", Integer, nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        UniqueConstraint("user_id", "topic"),
        CheckConstraint("percent BETWEEN 0 AND 100"),
    )
    op.create_index("ix_user_progress_user_id", "user_progress", ["user_id"])

    # These tables are accessed exclusively by the API's owning PostgreSQL role.
    if op.get_bind().dialect.name == "postgresql":
        for table in (
            "documents", "document_chunks", "conversations", "messages",
            "quizzes", "quiz_questions", "quiz_attempts", "flashcards",
            "study_notes", "user_progress",
        ):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("user_progress")
    op.drop_table("study_notes")
    op.drop_table("flashcards")
    op.drop_table("quiz_attempts")
    op.drop_table("quiz_questions")
    op.drop_table("quizzes")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("document_chunks")
    op.drop_table("documents")
    op.drop_index("ix_history_owner_time", table_name="chat_history")
    timestamps(False)
