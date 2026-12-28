from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.auth.jwt import create_access_token
from app.auth.limits import limits
from app.database.database import transaction
from app.database.models import (
    CardReview, ChatHistory, Conversation, Document, Flashcard, Message, Quiz, QuizAttempt, User,
)
from app.main import app
from app.repositories.analytics import Report
from app.repositories.study import OwnedRepository


def account(db):
    with transaction(db):
        user = User(email=f"{uuid4()}@example.org", name="Reader", hashed_password="fixture")
        db.add(user)
    return TestClient(app, headers={"Authorization": "Bearer " + create_access_token(user)}), user


@pytest.fixture
def reader(db):
    limits.windows.clear()
    yield account(db)
    limits.windows.clear()


def seed(db, user):
    repo = OwnedRepository(db, user)
    day = datetime(2025, 2, 1, tzinfo=timezone.utc)
    with transaction(db):
        repo.create(Document, filename="local.pdf", object_key=uuid4().hex, created_at=day, page_count=1)
        thread = repo.create(Conversation, title="Study", created_at=day)
        for i, role in enumerate(["user", "assistant", "user"]):
            repo.create(Message, conversation_id=thread.id, role=role, content="Q", position=i,
                        imported=i == 0, created_at=day)
        db.add(ChatHistory(user_email=user.email, question="Old", answer="A", created_at=day))
        for topic, results in [("Algebra", [(0, 1), (1, 2)]), ("Geometry", [(4, 5)]),
                               ("algebra", [(0, 1)]), ("Other", [(3, 5)])]:
            quiz = repo.create(Quiz, title="Source", settings={"topic": topic})
            for score, total in results:
                repo.create(QuizAttempt, quiz_id=quiz.id, score=score, total=total, created_at=day)
        card = repo.create(Flashcard, front="Q", back="A", right_count=2, wrong_count=1)
        repo.create(CardReview, card_id=card.id, correct=False, created_at=day)
        repo.create(CardReview, card_id=card.id, correct=True, created_at=day.replace(day=2))


def test_summary_and_isolation(db, reader):
    client, user = reader
    other, _ = account(db)
    seed(db, user)
    data = client.get("/analytics").json()
    assert (data["documents"], data["conversations"], data["questions"]) == (1, 1, 2)
    assert (data["quizzes_completed"], data["attempts"]) == (4, 5)
    assert (data["correct"], data["total"], data["accuracy"], data["average_score"]) == (8, 14, 57.1, 38)
    assert data["topics"]["weak"] == [dict(topic="Algebra", correct=1, total=4, accuracy=25)]
    assert data["topics"]["strong"] == [dict(topic="Geometry", correct=4, total=5, accuracy=80)]
    assert data["cards"]["recall"] == 66.7
    empty = other.get("/analytics").json()
    assert all(empty[k] == 0 for k in ("documents", "conversations", "questions", "attempts", "quizzes_completed"))
    assert empty["average_score"] is empty["accuracy"] is empty["cards"]["recall"] is None
    assert empty["topics"] == {"weak": [], "strong": []}
    assert other.get("/analytics/activity").json() == {"items": [], "next_offset": None}


def test_dates_and_pages(db, reader):
    client, user = reader
    seed(db, user)
    params = dict(start="2025-02-01", end="2025-02-01")
    data = client.get("/analytics", params=params).json()
    assert data["questions"] == 2 and data["attempts"] == 5
    assert data["cards"]["incorrect"] == 1 and data["cards"]["correct"] == 0
    assert client.get("/analytics?start=2025-02-02").json()["attempts"] == 0
    path = "/analytics/activity"
    expected = client.get(path, params=params).json()["items"]
    assert len(expected) == 10
    assert sum(item["score"] for item in expected if item["kind"] == "quiz") == 8
    items = []
    offset = 0
    while offset is not None:
        page = client.get(path, params=dict(params, limit=3, offset=offset)).json()
        items.extend(page["items"])
        offset = page["next_offset"]
    assert items == expected
    assert client.get(path + "?offset=300").json()["items"] == []


def test_review_and_import(db, reader):
    client, user = reader
    with transaction(db):
        original = ChatHistory(user_email=user.email, question="What?", answer="A")
        db.add(original)
        card = OwnedRepository(db, user).create(Flashcard, front="a", back="b", details={"citation": {}},
                                                 deck_id=uuid4())
    assert client.post("/conversations", json={"history_id": original.id}).status_code == 201
    path = f"/learning/cards/{card.id}/review"
    assert client.post(path, json={"correct": True}).status_code == 200
    assert client.post(path, json={"correct": True}).status_code == 409
    assert len(db.scalars(select(CardReview).where(CardReview.user_id == user.id)).all()) == 1
    result = client.get("/analytics?start=2000-01-01").json()
    assert result["questions"] == 1 and result["cards"]["correct"] == 1
    assert result["cards"]["due_now"] == 0


def test_errors(reader, monkeypatch):
    client, _ = reader
    for path in ("/analytics", "/analytics/activity"):
        assert TestClient(app).get(path).status_code == 401
        assert client.get(path + "?start=2025-01-02&end=2025-01-01").status_code == 422
        assert client.get(path + "?start=oops").status_code == 422
    for query in ("offset=-1", "limit=51", "limit=0"):
        assert client.get("/analytics/activity?" + query).status_code == 422

    def fail(*args):
        raise SQLAlchemyError("private details")

    monkeypatch.setattr(Report, "summary", fail)
    response = client.get("/analytics")
    assert response.status_code == 503 and "private" not in response.text
