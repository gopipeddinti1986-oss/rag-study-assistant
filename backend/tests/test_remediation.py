import secrets
import shutil
from types import SimpleNamespace

import pymupdf
import pytest
from sqlalchemy import text

from app.services import storage, preflight, processing, extraction
from app.database.models import Base


def test_key_rotation(monkeypatch):
    from app.auth import jwt
    user = SimpleNamespace(id=1, email="fixture@example.org", session_version=0)
    first = jwt.create_access_token(user)
    monkeypatch.setattr(jwt, "SECRET_KEY", secrets.token_urlsafe(48))
    assert jwt.verify_access_token(first) is None
    assert jwt.verify_access_token(jwt.create_access_token(user))["sub"] == "1"


def test_preflight(monkeypatch):
    for key in ("GROQ_API_KEY", "SMTP_PASSWORD", "SMTP_HOST", "SMTP_USER", "SMTP_FROM",
                "SUPABASE_SERVICE_ROLE_KEY", "CHROMA_DIR"):
        monkeypatch.setenv(key, "test-only")
    monkeypatch.setenv("RESET_ORIGIN", preflight.CORS_ORIGINS[0])
    monkeypatch.setenv("SUPABASE_URL", "https://abcdefghijklmnopqrst.supabase.co")
    monkeypatch.setenv("DOCUMENT_STORAGE", "supabase")
    monkeypatch.setattr(storage, "ENVIRONMENT", "production")
    monkeypatch.setattr(shutil, "which", lambda name: "fixture")
    preflight.verify_production()
    monkeypatch.setenv("SUPABASE_URL", "https://invalid.example")
    with pytest.raises(storage.StorageError):
        preflight.verify_production()
    monkeypatch.delenv("SMTP_PASSWORD")
    with pytest.raises(RuntimeError, match="SMTP_PASSWORD"):
        preflight.verify_production()


def test_object_owner_and_persistence(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path)
    key = "1/" + "f" * 32 + ".txt"
    from io import BytesIO
    storage.put("local", key, BytesIO(b"saved"), "text/plain", 5)
    doc = SimpleNamespace(object_key=key, user_id=2, filename="a.txt", storage="local", checksum=None)
    with pytest.raises(storage.StorageError), processing.materialize(doc):
        pytest.fail("Mismatched owner")
    doc.user_id = 1
    with processing.materialize(doc) as file:
        assert file.read_bytes() == b"saved"
    storage.remove("local", key)
    assert not (tmp_path / key).exists()


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract required")
def test_real_ocr(tmp_path):
    path = tmp_path / "scan.pdf"
    with pymupdf.open() as source, pymupdf.open() as scan:
        page = source.new_page(width=600, height=180)
        page.insert_text((30, 90), "Energy and motion", fontsize=32)
        image = scan.new_page(width=600, height=180)
        image.insert_image(image.rect, stream=page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes())
        scan.save(path)
    assert "energy" in next(extraction.pages(path))[1].lower()


def test_table_isolation(db):
    if db.get_bind().dialect.name != "postgresql":
        assert db.scalar(text("PRAGMA foreign_keys")) == 1
        return
    for name in Base.metadata.tables:
        assert db.scalar(text("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass(:name)"),
                         {"name": "public." + name})
        for role in db.scalars(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')")):
            assert not db.scalar(text("SELECT has_table_privilege(:role,:name,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')"),
                                 {"role": role, "name": "public." + name})
    if db.get_bind().url.database == "rag_test_release":
        # With a temporary SELECT grant, default-deny RLS must still hide the synthetic row.
        db.execute(text("INSERT INTO users (name,email,hashed_password) VALUES ('Test','rls@test.invalid','fixture')"))
        db.execute(text("GRANT SELECT ON users TO anon, authenticated"))
        for role in ("anon", "authenticated"):
            db.execute(text(f"SET LOCAL ROLE {role}"))
            assert db.scalar(text("SELECT count(*) FROM users")) == 0
            db.execute(text("RESET ROLE"))
        db.rollback()
