"""Application configuration loaded from environment variables."""

import os
import secrets
from urllib.parse import urlsplit
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]
ENVIRONMENT = os.getenv("APP_ENV", "production" if os.getenv("RENDER") else "development")
if os.getenv("RENDER") and ENVIRONMENT != "production":
    raise RuntimeError("Render requires APP_ENV=production")
if ENVIRONMENT not in {"development", "production", "test"}:
    raise RuntimeError("Invalid APP_ENV")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'database' / 'rag.db').as_posix()}",
)
if ENVIRONMENT == "test":
    DATABASE_URL = os.getenv("TEST_DATABASE_URL") or "sqlite:///:memory:"
    from sqlalchemy.engine import make_url
    test_url = make_url(DATABASE_URL)
    if test_url.get_backend_name() != "sqlite" and (
        test_url.host not in {"127.0.0.1", "localhost", "::1"}
        or not (test_url.database or "").startswith("rag_test_")
        or test_url.query
    ):
        raise RuntimeError("Use a disposable local rag_test_ database")
if ENVIRONMENT == "production" and not DATABASE_URL.startswith(
    ("postgres://", "postgresql://", "postgresql+psycopg://")
):
    raise RuntimeError("Production requires PostgreSQL DATABASE_URL")
SECRET_KEY = os.getenv("SECRET_KEY", "")
if ENVIRONMENT == "production" and (len(SECRET_KEY.strip()) < 32 or len(set(SECRET_KEY)) < 12
                                     or SECRET_KEY.lower().startswith(("replace-with", "your-", "change-me"))):
    raise RuntimeError("Set a strong production SECRET_KEY")
if not SECRET_KEY or SECRET_KEY.startswith("replace-with"):
    SECRET_KEY = secrets.token_urlsafe(48)
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads"))).resolve()
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", str(BASE_DIR / "database" / "chroma"))).resolve()
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

if ENVIRONMENT == "production" and not CORS_ORIGINS:
    raise RuntimeError("Set CORS_ORIGINS")
if not 1 <= ACCESS_TOKEN_EXPIRE_MINUTES <= 60:
    raise RuntimeError("Access lifetime must be between 1 and 60 minutes")
for origin in CORS_ORIGINS:
    parsed = urlsplit(origin)
    if (parsed.port == 0 or "\\" in origin or not parsed.hostname or parsed.username is not None or parsed.path or parsed.query
            or parsed.fragment or "*" in origin or any(c.isspace() for c in origin)
            or parsed.scheme not in {"http", "https"}
            or (parsed.scheme == "http" and (ENVIRONMENT == "production"
                or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}))):
        raise RuntimeError("Invalid CORS origin")
