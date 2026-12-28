import json
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api import routes
from app.auth.jwt import create_access_token
from app.auth.limits import limits
from app.database.database import transaction
from app.database.models import Document, Message, User
from app.main import app
from app.services import conversations, embeddings, grounding, llm


@pytest.fixture
def student(db):
    limits.windows.clear()
    def make():
        with transaction(db):
            user = User(name="Study", email=f"{uuid4()}@example.org", hashed_password="fixture")
            db.add(user)
        client = TestClient(app)
        client.headers["Authorization"] = "Bearer " + create_access_token(user)
        return client, user
    yield make
    limits.windows.clear()


def create(client, **fields):
    r = client.post("/conversations", json=fields)
    assert r.status_code == 201
    return "/conversations/" + r.json()["id"]


def send(client, path, question="What is energy?", **extra):
    return client.post(path + "/messages/stream", json=dict(question=question, **extra))


def history(client, path, **params):
    return client.get(path + "/messages", params=params).json()


def document(db, user):
    with transaction(db):
        doc = Document(user_id=user.id, filename="physics.pdf", object_key=uuid4().hex,
                       page_count=1, embedding_model=embeddings.MODEL_ID)
        db.add(doc)
    return doc


@pytest.fixture
def provider(monkeypatch):
    requests, prompts = [], []

    def retrieve(request, user, db):
        requests.append(request)
        return [dict(id="123_0", page=1, text="Energy is conserved.", filename="physics.pdf",
                     document_id=str(request.document_id))]

    def stream(messages):
        prompts.append(json.loads(messages[1]["content"]))
        line = json.dumps(dict(source="S1", quote="Energy is conserved.", answer="It is conserved."))
        yield line[:12]
        yield line[12:]

    monkeypatch.setattr(routes, "retrieve", retrieve)
    monkeypatch.setattr(routes, "stream_llm", stream)
    return requests, prompts


def test_thread_management(student, db):
    client, _ = student()
    first = create(client, title="First")
    second = create(client)
    page = client.get("/conversations?limit=1").json()
    assert page["next_offset"] == 1 and page["conversations"][0]["id"] == second.split("/")[-1]
    last = client.get("/conversations?offset=1&limit=1").json()
    assert last["next_offset"] is None and last["conversations"][0]["title"] == "First"
    assert client.patch(first, json={"title": "  "}).status_code == 422
    assert client.patch(first, json={"title": "Physics"}).json()["title"] == "Physics"
    assert client.get("/conversations?limit=0").status_code == 422
    assert client.get("/conversations/invalid/messages").status_code == 422
    assert client.get(f"/conversations/{uuid4()}/messages").status_code == 404
    result = send(client, first)
    assert grounding.INSUFFICIENT in result.text
    assert client.delete(first).status_code == 204
    assert client.get(first + "/messages").status_code == 404
    assert not db.scalar(select(Message).filter_by(conversation_id=UUID(first.split("/")[-1])))


def test_stream_order_resume_and_scope(student, provider, db):
    client, user = student()
    doc = document(db, user)
    requests, prompts = provider
    path = create(client, document_id=str(doc.id))
    stream = send(client, path, revision=0)
    assert "event: done" in stream.text and "123_0" in stream.text and "event: token" in stream.text
    assert send(client, path, revision=0).status_code == 409
    assert "event: done" in send(client, path, "Why is that?", revision=1).text
    assert requests[-1].document_id == doc.id and "What is energy?" in requests[-1].question
    assert prompts[-1]["question"] == "Why is that?"
    assert prompts[-1]["passages"] == {"S1": "Energy is conserved."}
    assert prompts[-1]["conversation_history"] == [
        {"role": "user", "content": "What is energy?"},
        {"role": "assistant", "content": "It is conserved. [S1]"}]
    data = history(client, path, limit=2)
    assert data["conversation"]["title"] == "What is energy?"
    assert [m["position"] for m in data["messages"]] == [2, 3]
    older = history(client, path, limit=2, before=data["next_before"])
    assert [m["role"] for m in older["messages"]] == ["user", "assistant"]
    assert older["messages"][1]["sources"][0]["excerpt"] == "Energy is conserved."
    assert older["next_before"] is None
    assert client.patch(path, json={"document_id": None}).status_code == 200
    assert "event: done" in send(client, path).text
    assert not prompts[-1]["conversation_history"] and requests[-1].document_id is None
    assert len(history(client, path)["messages"]) == 6


def test_isolation(student, db):
    a, user = student()
    b, _ = student()
    doc = document(db, user)
    path = create(a, document_id=str(doc.id))
    assert not b.get("/conversations").json()["conversations"]
    assert b.get(path + "/messages").status_code == 404
    assert b.patch(path, json={"title": "Other"}).status_code == 404
    assert b.delete(path).status_code == 404
    assert send(b, path).status_code == 404
    assert b.post("/conversations", json={"document_id": str(doc.id)}).status_code == 404
    assert b.patch(create(b), json={"document_id": str(doc.id)}).status_code == 404
    assert send(a, path, document_id=None).status_code == 422
    with transaction(db):
        db.delete(doc)
    assert send(a, path).status_code == 404
    assert TestClient(app).get(path + "/messages").status_code == 401


def test_history_bound(student, provider):
    client, _ = student()
    path = create(client)
    for i in range(6):
        assert "event: done" in send(client, path, f"Question {i}").text
    history_window = provider[1][-1]["conversation_history"]
    assert len(history_window) == 8 and history_window[0]["content"] == "Question 1"
    send(client, path, "資料" * 1000)
    send(client, path)
    history_window = provider[1][-1]["conversation_history"]
    assert len(json.dumps(history_window, ensure_ascii=False).encode()) <= conversations.HISTORY_BYTES
    assert history_window == []


def test_interrupted_provider(student, provider, monkeypatch):
    client, _ = student()
    path = create(client)
    def broken(messages):
        yield '{"source":"S1","quote":"Energy","answer":"Energy"}\n'
        raise llm.ProviderError("private diagnostics")
    monkeypatch.setattr(routes, "stream_llm", broken)
    result = send(client, path)
    assert "event: token" in result.text and "event: error" in result.text
    assert "diagnostics" not in result.text and "event: done" not in result.text
    assert history(client, path)["messages"] == []
    assert history(client, path)["conversation"]["revision"] == 0


def test_concurrent_writer(student, provider, monkeypatch):
    client, _ = student()
    path = create(client)
    original = routes.stream_llm
    def concurrent(messages):
        yield from original(messages)
        assert client.patch(path, json={"title": "Edited elsewhere"}).status_code == 200
    monkeypatch.setattr(routes, "stream_llm", concurrent)
    assert "event: error" in send(client, path).text
    assert history(client, path)["messages"] == []


def test_continue_legacy_question(student, db):
    from app.services.chat_service import save_chat
    client, user = student()
    other, _ = student()
    old = save_chat(db, user.email, "What is force?", "Mass times acceleration.")
    assert other.post("/conversations", json={"history_id": old.id}).status_code == 404
    path = create(client, history_id=old.id)
    items = history(client, path)["messages"]
    assert [m["content"] for m in items] == [old.question, old.answer]
    assert not items[1]["sources"]
    assert client.delete(path).status_code == 204
    assert client.get("/history").json()["history"][0]["id"] == old.id
