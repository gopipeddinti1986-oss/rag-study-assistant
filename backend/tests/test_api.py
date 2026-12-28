from uuid import uuid4

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api import routes
from app.services import embeddings, vector_store
from app.database.models import Document, DocumentChunk
from app.main import app


def test_existing_contracts(migrated, db, monkeypatch):
    client = TestClient(app)
    account = dict(name="Test Student", email=f"{uuid4()}@example.org", password="synthetic study passphrase 42")
    assert client.post("/auth/signup", json=account).status_code == 200
    assert client.post("/auth/signup", json=account).status_code == 400
    login = client.post("/auth/login", data=dict(username=account["email"], password=account["password"]))
    assert login.status_code == 200
    assert client.get("/documents").status_code == 401
    client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
    profile = client.get("/auth/me").json()
    assert profile["email"] == account["email"]
    assert client.get("/history").json() == {"history": []}
    monkeypatch.setattr(embeddings, "capacity", lambda: 254)
    monkeypatch.setattr(embeddings, "offsets", lambda s: [(0, len(s))])
    monkeypatch.setattr(embeddings, "create_embeddings", lambda chunks: [])
    monkeypatch.setattr(vector_store, "store_chunks", lambda chunks, *args: len(chunks))
    monkeypatch.setattr(vector_store, "delete_user_document", lambda *args: 1)
    for size in (2, 1):
        with pymupdf.open() as pdf:
            for i in range(size):
                pdf.new_page().insert_text((60, 60), "Example text")
            content = pdf.tobytes()
        result = client.post("/upload", files={"file": ("notes.pdf", content, "application/pdf")})
        assert result.status_code == 202 and result.json()["status"] == "queued"
        assert client.get("/documents").json()["documents"][0]["pages"] == size
        assert client.get("/documents/notes.pdf/file").content == content
        chunks = db.scalars(select(DocumentChunk).filter_by(user_id=profile["id"])).all()
        assert len(chunks) == size
        db.close()
        if size == 2:
            assert client.delete("/documents/notes.pdf").status_code == 200
    monkeypatch.setattr(routes, "retrieve", lambda *args: [
        dict(id="abc", text="Example text", filename="notes.pdf", page=1)])
    claim = '{"source":"S1","quote":"Example text","answer":"Example"}'
    monkeypatch.setattr(routes, "ask_llm", lambda prompt: claim)
    monkeypatch.setattr(routes, "stream_llm", lambda prompt: iter([claim]))
    assert client.post("/ask", json={"question": "Q"}).json()["answer"] == "Example [S1]"
    assert "event: done" in client.post("/ask/stream", json={"question": "Q2"}).text
    assert [item["question"] for item in client.get("/history").json()["history"]] == ["Q2", "Q"]
    assert client.delete("/documents/notes.pdf").status_code == 200
    assert db.scalar(select(Document).filter_by(user_id=profile["id"])) is None
