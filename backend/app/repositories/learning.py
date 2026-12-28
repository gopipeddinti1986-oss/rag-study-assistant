"""Persist validated materials in the existing owner-scoped study tables."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from app.database.models import Flashcard, Quiz, QuizAttempt, QuizQuestion, StudyNote
from app.repositories.study import OwnedRepository
from app.services.learning import export_text

NOTES = {"summary", "notes"}


def require(db, user, model, key):
    row = OwnedRepository(db, user).get(model, key)
    if row is None:
        raise HTTPException(404, "Study material not found.")
    return row


def persist(db, user, request, docs, items, coverage):
    repo = OwnedRepository(db, user)
    title = request.topic or ", ".join(d.filename for d in docs)
    if request.first_page:
        title += f" · pp. {request.first_page}–{request.last_page}"
    title = title[:255]
    settings = {**request.model_dump(mode="json"), "coverage": coverage}
    if request.kind in NOTES:
        return repo.create(StudyNote, title=title, body=export_text(title, items),
                           details={"settings": settings, "items": items}).id
    if request.kind == "flashcards":
        deck = uuid4()
        for item in items:
            repo.create(Flashcard, deck_id=deck, front=item["front"], back=item["back"],
                        details=dict(title=title, settings=settings, citation=item["citation"]))
        return deck
    quiz = repo.create(Quiz, title=title, settings=settings)
    for i, item in enumerate(items):
        repo.create(QuizQuestion, quiz_id=quiz.id, position=i,
                    question=item["question"], answer=item["answer"],
                    details={k: v for k, v in item.items() if k not in {"question", "answer"}})
    return quiz.id


def listing(db, user, kind, offset):
    if kind == "flashcards":
        key = Flashcard.deck_id
        query = select(key, func.min(Flashcard.details["title"].as_string()),
                       func.max(Flashcard.created_at)).where(
            Flashcard.user_id == user.id, key.is_not(None)).group_by(key)
    else:
        model = StudyNote if kind in NOTES else Quiz
        settings = StudyNote.details["settings"] if kind in NOTES else Quiz.settings
        query = select(model.id, model.title, model.created_at).where(
            model.user_id == user.id, settings["kind"].as_string() == kind)
    cols = list(query.selected_columns)
    rows = db.execute(query.order_by(cols[2].desc(), cols[0].desc()).offset(offset).limit(21)).all()
    return dict(materials=[dict(id=key, title=title, created_at=when) for key, title, when in rows[:20]],
                next_offset=offset + 20 if len(rows) > 20 else None)


def card_data(card):
    return dict(id=card.id, front=card.front, back=card.back, citation=card.details["citation"],
                edited=card.details.get("edited", False), right=card.right_count,
                wrong=card.wrong_count, due_at=card.due_at,
                due=card.due_at is None or card.due_at <= datetime.now(timezone.utc))


def material(db, user, kind, key):
    if kind == "flashcards":
        cards = db.scalars(select(Flashcard).where(
            Flashcard.user_id == user.id, Flashcard.deck_id == key
        ).order_by(Flashcard.due_at.asc().nulls_first(), Flashcard.id)).all()
        if not cards:
            raise HTTPException(404, "Deck not found.")
        return dict(id=key, title=cards[0].details["title"], settings=cards[0].details["settings"],
                    items=[card_data(c) for c in cards])
    if kind in NOTES:
        note = require(db, user, StudyNote, key)
        if not note.details or note.details["settings"]["kind"] != kind:
            raise HTTPException(404, "Notes not found.")
        return dict(id=key, title=note.title, **note.details)
    quiz = require(db, user, Quiz, key)
    if not quiz.settings or quiz.settings["kind"] != kind:
        raise HTTPException(404, "Questions not found.")
    questions = []
    for q in quiz.questions:
        item = dict(question=q.question, **q.details)
        if kind == "practice" or item["format"] == "descriptive":
            item["answer"] = q.answer
        else:
            item.pop("explanation")
            item.pop("citation")
        questions.append(item)
    results = db.scalars(select(QuizAttempt).where(
        QuizAttempt.user_id == user.id, QuizAttempt.quiz_id == key
    ).order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc()).limit(10))
    return dict(id=key, title=quiz.title, settings=quiz.settings, items=questions,
                attempts=[dict(score=a.score, total=a.total, created_at=a.created_at,
                               responses=a.responses) for a in results])
