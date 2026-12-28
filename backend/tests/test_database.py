from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from pathlib import Path
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from app.database.database import engine, transaction
from app.database.models import (
    Base, User, Document, DocumentChunk, Conversation, Message, Quiz, QuizQuestion,
    QuizAttempt, Flashcard, StudyNote, UserProgress,
)
from app.repositories.study import OwnedRepository, find_user, history_for
from app.services.chat_service import save_chat


def user(db):
    row = User(name="Student", email=f"{uuid4()}@example.org", hashed_password="fixture")
    db.add(row)
    db.flush()
    return row


def test_migrations(migrated, db):
    assert db.scalar(text("SELECT 1")) == 1
    db.close()
    command.downgrade(migrated, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    command.upgrade(migrated, "0001")
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users(name,email,hashed_password,created_at) VALUES ('Old','old@example.org','x','2020-01-02 12:30:00')"))
        conn.execute(text("INSERT INTO chat_history(user_email,question,answer) VALUES ('old@example.org','q','a')"))
    if engine.dialect.name == "postgresql" and engine.url.database == "rag_test_release":
        rehearse_legacy()
    for target in ["head", "0001", "head"]:
        if target == "head":
            command.upgrade(migrated, target)
            command.check(migrated)
            old = find_user(db, "old@example.org")
            assert old.created_at == datetime(2020, 1, 2, 12, 30, tzinfo=timezone.utc)
            assert old.history[0].answer == "a"
            assert old.hashed_password == "x" and old.history[0].question == "q"
            assert old.history[0].created_at.tzinfo
            db.close()
        else:
            command.downgrade(migrated, target)
    assert set(Base.metadata.tables) <= set(inspect(engine).get_table_names())


def rehearse_legacy():
    """Only the isolated release cluster has synthetic client roles and a non-superuser owner."""
    with engine.connect() as conn:
        if conn.scalar(text("SELECT count(*) FROM pg_roles WHERE rolname IN ('anon','authenticated')")) != 2:
            pytest.fail("Use the release cluster with NOLOGIN test roles")
        assert not conn.scalar(text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user"))
        conn.exec_driver_sql("GRANT ALL ON users, chat_history TO anon, authenticated")
        conn.commit()
        conn.exec_driver_sql(Path("ops/contain_legacy.sql").read_text(encoding="utf8"), execution_options={"no_parameters": True})
        conn.commit()
        for role in ("anon", "authenticated"):
            for table in ("users", "chat_history"):
                conn.exec_driver_sql(f"SET LOCAL ROLE {role}")
                with pytest.raises(Exception) as err:
                    conn.exec_driver_sql(f"SELECT 1 FROM {table} LIMIT 0")
                assert getattr(err.value.orig, "sqlstate", None) == "42501"
                conn.rollback()
        # Round trip only this synthetic legacy dataset. Production uses a full backup.
        with conn.connection.driver_connection.cursor() as cursor:
            for table in ("users", "chat_history"):
                cursor.execute(f"CREATE TEMP TABLE restored_{table} (LIKE {table})")
                with cursor.copy(f"COPY {table} TO STDOUT WITH (FORMAT BINARY)") as src:
                    archive = b"".join(bytes(chunk) for chunk in src)
                with cursor.copy(f"COPY restored_{table} FROM STDIN WITH (FORMAT BINARY)") as dest:
                    dest.write(archive)
                cursor.execute(f"SELECT * FROM {table} EXCEPT ALL SELECT * FROM restored_{table}")
                assert cursor.fetchall() == []
                cursor.execute(f"SELECT count(*) FROM restored_{table}")
                assert cursor.fetchone()[0] == 1
        conn.rollback()


def test_crud_and_ownership(db):
    with transaction(db):
        a, b = user(db), user(db)
        repo, other = OwnedRepository(db, a), OwnedRepository(db, b)
        doc = repo.create(Document, filename="a.pdf", object_key=str(uuid4()), page_count=2)
        repo.create(DocumentChunk, document_id=doc.id, page=1, position=0, vector_key="a")
        thread = repo.create(Conversation, title="Example")
        repo.create(Message, conversation_id=thread.id, role="user", content="Hi", position=0)
        quiz = repo.create(Quiz, title="Example")
        repo.create(QuizQuestion, quiz_id=quiz.id, question="Q", answer="A", position=0)
        repo.create(QuizAttempt, quiz_id=quiz.id, score=1, total=2)
        repo.create(Flashcard, front="Q", back="A")
        repo.create(UserProgress, topic="Math", percent=20)
        note = repo.create(StudyNote, title="Draft", body="abc")
        assert isinstance(note.id, UUID)
        assert doc.chunks[0].document == doc
        assert thread.messages[0].content == "Hi"
        assert quiz.questions[0].answer == "A" and quiz.attempts[0].score == 1
        for model in [Document, DocumentChunk, Conversation, Message, Quiz, QuizQuestion,
                      QuizAttempt, Flashcard, StudyNote, UserProgress]:
            assert repo.list(model) and not other.list(model)
        assert other.get(StudyNote, note.id) is None
        assert other.update(StudyNote, note.id, title="bad") is None
        assert not other.delete(StudyNote, note.id)
        assert repo.update(StudyNote, note.id, title="Final").title == "Final"
        assert repo.delete(Document, doc.id)
        assert not repo.list(DocumentChunk)
    save_chat(db, a.email, "hello", "world")
    assert history_for(db, a.email, 1)[0].user == a
    assert not history_for(db, b.email, 10)


def test_constraints_and_rollback(db):
    with transaction(db):
        a, b = user(db), user(db)
        quiz = OwnedRepository(db, a).create(Quiz, title="Q")
    for model, fields in [
        (QuizAttempt, dict(user_id=b.id, quiz_id=quiz.id, score=1, total=1)),
        (QuizAttempt, dict(user_id=a.id, quiz_id=quiz.id, score=2, total=1)),
        (UserProgress, dict(user_id=a.id, topic="x", percent=101)),
        (User, dict(email=b.email, name="Duplicate", hashed_password="x")),
    ]:
        with pytest.raises(IntegrityError), transaction(db):
            OwnedRepository(db, a).create(StudyNote, title="rollback", body="x")
            db.add(model(**fields))
        assert not OwnedRepository(db, a).list(StudyNote)
