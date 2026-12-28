"""Restrict direct client roles on the application-owned PostgreSQL tables."""
from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"

TABLES = ("users", "chat_history", "documents", "document_chunks", "conversations",
          "messages", "quizzes", "quiz_questions", "quiz_attempts", "flashcards",
          "study_notes", "user_progress", "card_reviews", "alembic_version")


def upgrade():
    db = op.get_bind()
    if db.dialect.name != "postgresql":
        return
    roles = db.scalars(sa.text("SELECT rolname FROM pg_roles WHERE rolname IN ('authenticated','anon')")).all()
    targets = ", ".join(["PUBLIC", *roles])
    for name in TABLES:
        table = f'public."{name}"'
        if name != "alembic_version":
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL PRIVILEGES ON TABLE {table} FROM {targets}")
        for role in roles:
            if db.scalar(sa.text(
                "SELECT has_table_privilege(:role, :tab, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE') "
                "OR has_any_column_privilege(:role, :tab, 'SELECT,INSERT,UPDATE')"
            ), dict(role=role, tab=table)):
                raise RuntimeError("Unexpected inherited or column grants. Review role membership.")
    for name in ("users", "chat_history"):
        sequence = db.scalar(sa.text(
            "SELECT pg_get_serial_sequence(:tab, 'id')::regclass::oid"
        ), dict(tab="public." + name))
        if sequence:
            quoted = db.scalar(sa.text(
                "SELECT quote_ident(n.nspname)||'.'||quote_ident(c.relname) "
                "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.oid=:oid"
            ), dict(oid=sequence))
            op.execute(f"REVOKE ALL PRIVILEGES ON SEQUENCE {quoted} FROM {targets}")


def downgrade():
    # Rollback must never reopen direct access to account data.
    pass
