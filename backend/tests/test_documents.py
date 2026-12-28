from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from zipfile import ZipFile

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.jwt import create_access_token
from app.auth.limits import limits
from app.database.models import Document, DocumentChunk, User
from app.jobs import documents as jobs
from app.main import app
from app.services import embeddings, extraction, storage, vector_store


@pytest.mark.parametrize("key, bearer", [("sb_secret_example", False), ("legacy.fixture.jwt", True)])
def test_storage_auth_headers(monkeypatch, key, bearer):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", key)
    session, _ = storage.client("1/" + uuid4().hex + ".pdf")
    with session:
        assert session.headers["apikey"] == key
        assert session.headers.get("Authorization") == (f"Bearer {key}" if bearer else None)


def account(db):
    user = User(name="Fixture", email=f"{uuid4()}@example.org", hashed_password="fixture")
    db.add(user)
    db.commit()
    client = TestClient(app)
    client.headers["Authorization"] = "Bearer " + create_access_token(user)
    return client


def mock_offsets(monkeypatch):
    monkeypatch.setattr(embeddings, "capacity", lambda: 254)
    monkeypatch.setattr(embeddings, "offsets", lambda s: [(i, i + 1) for i in range(len(s))])


@pytest.fixture
def library(db, monkeypatch):
    mock_offsets(monkeypatch)
    limits.windows.clear()
    state = SimpleNamespace(objects={}, vectors={}, client=account(db), other=account(db),
                            offline=False, failing=False, cleanup_error=False)
    monkeypatch.setenv("DOCUMENT_STORAGE", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://fixture.example.org")
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "private")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fixture")

    def transport(request):
        assert request.headers["apikey"] == "fixture"
        assert request.headers["Authorization"] == "Bearer fixture"
        assert request.url.host == "fixture.example.org"
        route = request.url.path.removeprefix("/storage/v1/object/")
        if state.offline:
            return httpx.Response(503)
        if request.method == "POST":
            assert route.startswith("private/")
            key = route.removeprefix("private/")
            assert key not in state.objects
            state.objects[key] = request.read()
        elif request.method == "GET":
            assert route.startswith("private/")
            return httpx.Response(200, content=state.objects[route.removeprefix("private/")])
        else:
            import json
            assert request.method == "DELETE" and route == "private"
            for key in json.loads(request.read())["prefixes"]:
                state.objects.pop(key, None)
        return httpx.Response(200)

    client_class = httpx.Client
    monkeypatch.setattr(storage, "httpx", SimpleNamespace(
        Client=lambda **kw: client_class(transport=httpx.MockTransport(transport), **kw)))

    def embed(texts):
        if state.failing:
            raise RuntimeError("internal diagnostics")
        import numpy as np
        return np.ones((len(texts), 1))

    class Collection:
        def __init__(self, email, model=None):
            self.vectors = state.vectors.setdefault(email, {})

        def get(self, where, include):
            return {"ids": [k for k, v in self.vectors.items() if all(v[1][k2] == value for k2, value in where.items())]}

        def delete(self, ids=None, where=None):
            if state.cleanup_error:
                raise RuntimeError("unavailable")
            for key in (ids if ids is not None else self.get(where, [])["ids"]):
                self.vectors.pop(key)

        def add(self, ids, documents, metadatas, embeddings):
            for key, text, meta in zip(ids, documents, metadatas):
                assert key not in self.vectors
                self.vectors[key] = (text, meta)

    monkeypatch.setattr(vector_store, "get_user_collection", Collection)
    monkeypatch.setattr(embeddings, "create_embeddings", embed)
    yield state
    limits.windows.clear()


def send(client, name, data, mime=None):
    return client.post("/upload", files={"file": (name, data, mime or extraction.MIME.get(Path(name).suffix, "text/plain"))})


def rows(client):
    return client.get("/documents").json()["documents"]


def pdf(*pages):
    with pymupdf.open() as doc:
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_text((60, 90), text)
        return doc.tobytes()


def test_pdf_lifecycle(library, db):
    c, other = library.client, library.other
    content = pdf("Hello", "World")
    response = send(c, "notes.pdf", content)
    assert response.status_code == 202 and response.json()["status"] == "queued"
    row, = rows(c)
    assert row["status"] == "ready" and row["pages"] == row["chunks"] == 2
    assert c.get("/documents/notes.pdf/file").content == content
    assert send(c, "copy.pdf", content).status_code == 409
    assert send(c, "notes.pdf", pdf("New")).status_code == 409
    assert len(library.objects) == 1 and "notes" not in next(iter(library.objects))
    assert not rows(other)
    for method, path in [("GET", "/file"), ("POST", "/retry"), ("DELETE", "")]:
        assert other.request(method, "/documents/notes.pdf" + path).status_code == 404
    assert send(other, "notes.pdf", content).status_code == 202
    assert len(library.objects) == 2
    result = c.delete("/documents/notes.pdf")
    assert result.json()["removed_chunks"] == 2
    assert not rows(c) and len(library.objects) == 1
    assert sorted(map(len, library.vectors.values())) == [0, 2]
    assert other.get("/documents/notes.pdf/file").content == content
    from uuid import UUID
    assert db.scalar(select(DocumentChunk).where(DocumentChunk.document_id == UUID(row["id"]))) is None


def test_bad_inputs(library, monkeypatch):
    c = library.client
    for name, data, mime, code in [
        ("notes.pdf", b"wrong", None, 400), ("test.exe", b"MZ", None, 400),
        ("test.pdf", pdf("ok"), "text/plain", 415), ("a.txt", b"\x00", None, 400),
        ("a.txt", b"  ", None, 422), ("a.pdf", b"", None, 422),
        ("test.docx", b"PK\x03\x04bad", None, 400),
    ]:
        assert send(c, name, data, mime).status_code == code
    monkeypatch.setattr(storage, "LIMIT", 100)
    assert send(c, "notes.txt", b"a" * 101).status_code == 413
    assert not rows(c) and not library.objects


@pytest.mark.parametrize("content", [pdf(""), b"%PDF-1.4 broken"])
def test_unreadable_pdf(library, content):
    assert send(library.client, "bad.pdf", content).status_code == 202
    row, = rows(library.client)
    assert row["status"] == "failed" and row["error"] and not row["chunks"]
    assert library.client.delete("/documents/bad.pdf").status_code == 200


def test_retry_and_cleanup(library):
    c = library.client
    library.offline = True
    assert send(c, "a.txt", b"abc").status_code == 503
    assert not rows(c)
    library.offline = False
    library.failing = True
    assert send(c, "a.txt", b"abc").status_code == 202
    row, = rows(c)
    assert row["status"] == "failed" and "diagnostics" not in str(row)
    library.failing = False
    assert c.post("/documents/a.txt/retry").status_code == 202
    row, = rows(c)
    assert row["status"] == "ready" and row["attempts"] == 2
    library.cleanup_error = True
    assert c.delete("/documents/a.txt").status_code == 503
    assert rows(c)[0]["status"] == "delete_failed" and library.objects
    library.cleanup_error = False
    library.offline = True
    assert c.delete("/documents/a.txt").status_code == 503
    library.offline = False
    assert c.delete("/documents/a.txt").status_code == 200
    assert not rows(c) and not library.objects


def test_batching_and_restart(library, db):
    c = library.client
    assert send(c, "notes.txt", b"hello" * 4001).status_code == 202
    assert rows(c)[0]["chunks"] == 111
    assert c.get("/documents/notes.txt/file?page=6").text == "hello"
    doc = db.scalar(select(Document).filter_by(object_key=next(iter(library.objects))))
    doc.status = "processing"
    db.commit()
    assert doc.id in jobs.resume()
    jobs.process(doc.id)
    jobs.process(doc.id)
    assert rows(c)[0]["attempts"] == 2
    assert len(next(iter(library.vectors.values()))) == 111


def office(ext):
    main = "word/document.xml" if ext == ".docx" else "ppt/presentation.xml"
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr("[Content_Types].xml", f'<Types><Override PartName="/{main}" ContentType="{extraction.MIME[ext]}.main+xml"/></Types>')
        if ext == ".docx":
            archive.writestr(main, '<document><p><t>First</t><br type="page"/><t>Second</t></p></document>')
        else:
            archive.writestr(main, '<presentation xmlns:r="urn:r"><sldId r:id="b"/><sldId r:id="a"/></presentation>')
            archive.writestr("ppt/_rels/presentation.xml.rels",
                '<rels><rel Id="a" Target="slides/slide1.xml"/><rel Id="b" Target="slides/slide2.xml"/></rels>')
            archive.writestr("ppt/slides/slide1.xml", "<slide><t>Second</t></slide>")
            archive.writestr("ppt/slides/slide2.xml", "<slide><t>First</t></slide>")
    return buf.getvalue()


@pytest.mark.parametrize("ext", [".docx", ".pptx"])
def test_office(library, ext):
    c = library.client
    assert send(c, "demo" + ext, office(ext)).status_code == 202
    assert rows(c)[0]["pages"] == 2
    assert c.get("/documents/demo" + ext + "/file?page=2").text == "Second"
    assert [(text, m["page"]) for text, m in next(iter(library.vectors.values())).values()] == [
        ("First", 1), ("Second", 2)]


def test_scanned_pdf(library, monkeypatch):
    import shutil
    with pymupdf.open() as source, pymupdf.open() as scan:
        page = source.new_page(width=500, height=120)
        page.insert_text((35, 75), "STUDY NOTES", fontsize=48)
        image = scan.new_page(width=500, height=120)
        image.insert_image(image.rect, pixmap=page.get_pixmap())
        data = scan.tobytes()
    if not shutil.which("tesseract"):
        monkeypatch.setattr(extraction, "ocr", lambda page: "STUDY NOTES")
    assert send(library.client, "scan.pdf", data).status_code == 202
    assert rows(library.client)[0]["status"] == "ready"
    assert "STUDY" in next(iter(next(iter(library.vectors.values())).values()))[0]
