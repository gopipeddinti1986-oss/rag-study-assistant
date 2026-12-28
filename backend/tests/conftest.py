import os
import secrets
import tempfile
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix="study_test_"))
os.environ.pop("RENDER", None)
os.environ.pop("RESEND_API_KEY", None)
os.environ["VECTOR_BACKEND"] = "chroma"
os.environ.update(APP_ENV="test", DOCUMENT_STORAGE="local", DATABASE_URL="", SECRET_KEY=secrets.token_urlsafe(48),
                  UPLOAD_DIR=str(root / "uploads"), CHROMA_DIR=str(root / "chroma"),
                  GROQ_API_KEY="", PYTHON_DOTENV_DISABLED="1")
if not os.getenv("TEST_DATABASE_URL"):
    os.environ["TEST_DATABASE_URL"] = "sqlite:///" + (root / "test.db").as_posix()
elif not os.environ["TEST_DATABASE_URL"].startswith("postgresql://"):
    raise RuntimeError("Omit TEST_DATABASE_URL for temporary SQLite")

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from app.database.database import engine, SessionLocal


@pytest.fixture(scope="session")
def migrated():
    if inspect(engine).get_table_names():
        pytest.fail("Tests require a fresh empty database")
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    yield config
    engine.dispose()


@pytest.fixture
def db(migrated):
    with SessionLocal() as session:
        yield session
