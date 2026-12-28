import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.jwt import create_access_token
from app.auth.limits import limits
from app.database.database import transaction
from app.database.models import Document, DocumentChunk, Flashcard, User
from app.main import app
from app.services import embeddings, llm, retriever, vector_store

TEXT = "The derivative is the instantaneous rate of change."
REF = {"source": "S1", "quote": TEXT}
SECTION = dict(REF, heading="Calculus", subheading="Rates", text=TEXT, concept="Derivative",
               definition=TEXT, revision="Recall the definition of a derivative.")
QUESTION = dict(REF, format="mcq", question="What does a derivative measure?",
                options=["Rate of change", "Area", "Mass", "Energy"], answer="Rate of change",
                explanation=TEXT)
CARD = dict(REF, front="Define derivative.", back=TEXT)
KINDS = {"summary": SECTION, "notes": SECTION, "quiz": QUESTION,
         "practice": QUESTION, "flashcards": CARD}


@pytest.fixture
def setup(db, monkeypatch):
    limits.windows.clear()
    def account():
        with transaction(db):
            user = User(name="Reader", email=f"{uuid4()}@example.org", hashed_password="fixture")
            db.add(user)
        client = TestClient(app)
        client.headers["Authorization"] = "Bearer " + create_access_token(user)
        return client, user

    client, user = account()
    other, _ = account()
    with transaction(db):
        doc = Document(user_id=user.id, filename="math.pdf", page_count=3, object_key=uuid4().hex,
                       embedding_model=embeddings.MODEL_ID)
        db.add(doc)
        db.flush()
        db.add(DocumentChunk(user_id=user.id, document_id=doc.id, page=2, position=0, vector_key="abc"))
    state = SimpleNamespace(c=client, other=other, doc=doc, result=None, called=0)
    def model(messages):
        state.called += 1
        state.prompt = json.loads(messages[1]["content"])
        if isinstance(state.result, Exception):
            raise state.result
        return state.result if isinstance(state.result, str) else json.dumps(state.result)

    def get(ids, where, include):
        assert ids == ["abc"] and {"owner_id": user.id} in where["$and"]
        return dict(ids=ids, documents=[TEXT], metadatas=[dict(owner_id=user.id, document_id=str(doc.id),
                    page=2, filename=doc.filename, model=embeddings.MODEL_ID)])

    monkeypatch.setattr(llm, "structured", model)
    monkeypatch.setattr(vector_store, "get_user_collection", lambda email: SimpleNamespace(get=get))
    yield state
    limits.windows.clear()


def generate(s, kind, **fields):
    body = dict(kind=kind, document_ids=[str(s.doc.id)], count=1, format="mcq")
    return s.c.post("/learning/generate", json={**body, **fields})


@pytest.mark.parametrize("kind", KINDS)
def test_modules(setup, kind):
    s = setup
    s.result = {"items": [KINDS[kind]]}
    response = generate(s, kind)
    assert response.status_code == 201, response.text
    data = response.json()
    path = f"/learning/{kind}"
    key = data["id"]
    assert s.c.get(path).json()["materials"][0]["id"] == key
    assert s.c.get(f"{path}/{key}").json() == data
    assert s.other.get(path).json()["materials"] == []
    assert s.other.get(f"{path}/{key}").status_code == 404
    assert s.other.post("/learning/generate", json=dict(kind=kind, document_ids=[str(s.doc.id)])).status_code == 404
    assert s.called == 1
    item = data["items"][0]
    if kind == "quiz":
        assert "answer" not in item and "explanation" not in item
    else:
        assert item["citation"]["excerpt"] == TEXT and item["citation"]["page"] == 2
    if kind == "notes":
        url = f"/learning/notes/{key}/export"
        result = s.c.get(url)
        assert TEXT in result.text and "math.pdf, page 2" in result.text
        assert "attachment" in result.headers["content-disposition"]
        assert s.other.get(url).status_code == 404


@pytest.mark.parametrize("kind", KINDS)
def test_bad_generations(setup, kind):
    s = setup
    for bad, code in [
        ("not JSON", 502), ({"items": [{"unexpected": "value"}]}, 502),
        ({"unsupported": True}, 422), ({"items": [dict(KINDS[kind], source="S9")]}, 422),
        ({"items": [dict(KINDS[kind], quote="Fabricated evidence")]}, 422),
        (llm.ProviderError("private diagnostic"), 503)
    ]:
        s.result = bad
        response = generate(s, kind)
        assert response.status_code == code and "private diagnostic" not in response.text
    assert not s.c.get("/learning/" + kind).json()["materials"]


@pytest.mark.parametrize("kind", KINDS)
def test_no_evidence(setup, kind, db):
    s = setup
    assert generate(s, kind, document_ids=[]).status_code == 422
    assert generate(s, kind, document_ids=[str(uuid4())]).status_code == 404
    with transaction(db):
        db.delete(db.scalar(select(DocumentChunk).filter_by(document_id=s.doc.id)))
    assert generate(s, kind).status_code == 422
    with transaction(db):
        s.doc.status = "processing"
    assert generate(s, kind).status_code == 409
    assert s.called == 0


def test_attempts(setup):
    s = setup
    s.result = {"items": [QUESTION, dict(QUESTION, format="true_false", question="Is a derivative a rate?",
                                        options=["True", "False"], answer="True"),
                          dict(QUESTION, format="descriptive", question="Explain derivatives.",
                               options=[], answer=TEXT)]}
    quiz = generate(s, "quiz", count=3, difficulty="hard", format="mixed").json()
    assert s.prompt["difficulty"] == "hard" and s.prompt["count"] == 3
    url = "/learning/quiz/" + quiz["id"]
    body = dict(answers=["Rate of change", "False", "The instantaneous rate."], self_marks={"2": True})
    assert s.other.post(url + "/attempts", json=body).status_code == 404
    assert s.c.post(url + "/attempts", json={**body, "self_marks": {"0": True}}).status_code == 422
    response = s.c.post(url + "/attempts", json=body)
    assert response.status_code == 201, response.text
    result = s.c.get(url).json()["attempts"][0]
    assert (result["score"], result["total"]) == (2, 3)
    assert result["responses"][2]["self_assessed"] and result["responses"][0]["citation"]["page"] == 2
    assert result["responses"][1]["answer"] == "True"


def test_deck(setup, db):
    s = setup
    s.result = {"items": [CARD]}
    deck = generate(s, "flashcards").json()
    path = "/learning/cards/" + deck["items"][0]["id"]
    edit = dict(front="New question", back="New answer")
    assert s.other.patch(path, json=edit).status_code == 404
    assert s.other.post(path + "/review", json={"correct": True}).status_code == 404
    assert s.c.patch(path, json=edit).json()["edited"]
    def rate(correct):
        return s.c.post(path + "/review", json={"correct": correct})
    now = datetime.now(timezone.utc)
    first = rate(True).json()
    assert first["right"] == 1 and datetime.fromisoformat(first["due_at"]) >= now + timedelta(days=1)
    assert rate(True).status_code == 409
    from uuid import UUID
    with transaction(db):
        row = db.get(Flashcard, UUID(first["id"]))
        row.due_at = now
    second = rate(True).json()
    assert datetime.fromisoformat(second["due_at"]) >= now + timedelta(days=2)
    with transaction(db):
        row.due_at = now - timedelta(days=1)
    assert rate(False).json()["wrong"] == 1
    saved = s.c.get("/learning/flashcards/" + deck["id"]).json()["items"][0]
    assert saved["front"] == edit["front"] and saved["right"] == 2 and not saved["due"]


def test_scope_and_duplicates(setup, monkeypatch):
    s = setup
    s.result = {"items": [SECTION]}
    assert generate(s, "summary", first_page=1, last_page=1).status_code == 422
    assert generate(s, "summary", first_page=2, last_page=2).status_code == 201
    assert generate(s, "quiz", count=11).status_code == 422
    s.result = {"items": [QUESTION, dict(QUESTION, question=QUESTION["question"].upper())]}
    assert generate(s, "quiz", count=2).status_code == 502
    s.result = {"items": [dict(QUESTION, answer="unlisted")]}
    assert generate(s, "quiz").status_code == 502

    def search(collection, topic, owner, documents, k):
        assert topic == "Derivative" and documents == {str(s.doc.id): "math.pdf"}
        return [dict(id="abc", document_id=str(s.doc.id), page=2, text=TEXT, filename="math.pdf")]
    monkeypatch.setattr(retriever, "search", search)
    s.result = {"items": [QUESTION]}
    assert generate(s, "practice", style="topic", topic="Derivative").status_code == 201
    assert s.prompt["style"] == "topic"


def test_long_document_budget(setup, db, monkeypatch):
    from app.services import grounding, learning
    from app.schemas.learning import Generate
    doc = setup.doc
    with transaction(db):
        for i in range(1, 30):
            db.add(DocumentChunk(user_id=doc.user_id, document_id=doc.id, position=i,
                                 vector_key=str(i), page=3))

    def get(ids, **kwargs):
        return dict(ids=ids, documents=[TEXT] * len(ids), metadatas=[
            dict(owner_id=doc.user_id, document_id=str(doc.id), filename=doc.filename,
                 page=2 if key == "abc" else 3, model=embeddings.MODEL_ID) for key in ids])

    monkeypatch.setattr(vector_store, "get_user_collection", lambda _: SimpleNamespace(get=get))
    monkeypatch.setattr(grounding, "CONTEXT_BYTES", 160)
    user = db.get(User, doc.user_id)
    request = Generate(kind="summary", document_ids=[doc.id])
    sources, total = learning.evidence(db, user, [doc], request)
    assert total == 30
    assert [row["id"] for row in sources.values()] == ["abc", "29"]
