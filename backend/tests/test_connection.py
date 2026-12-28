from sqlalchemy import text
from app.database.database import engine, build_engine


def test_connection_and_pool(migrated):
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT 1")) == 1
        if engine.dialect.name == "postgresql":
            assert conn.scalar(text("SELECT current_database()")).startswith("rag_test_")
            assert conn.scalar(text("SELECT relrowsecurity FROM pg_class WHERE oid='documents'::regclass"))
        else:
            assert conn.scalar(text("PRAGMA foreign_keys")) == 1
    engine.dispose()
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT 1")) == 1


def test_supabase_url_without_connecting(monkeypatch):
    monkeypatch.setenv("DB_POOL_SIZE", "3")
    candidate = build_engine("postgresql://postgres.example@localhost:5432/rag_test_example")
    assert candidate.dialect.driver == "psycopg"
    assert candidate.pool.size() == 3
    candidate.dispose()
