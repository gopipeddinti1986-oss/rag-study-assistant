from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import get_current_user
from app.database.database import get_db, transaction
from app.database.models import CardReview, Flashcard, Quiz, QuizAttempt, StudyNote, User
from app.repositories import learning as library
from app.repositories.study import OwnedRepository
from app.schemas.learning import Attempt, EditCard, Generate, Kind, Review
from app.services import learning

router = APIRouter(prefix="/learning", tags=["Learning tools"])


@router.post("/generate", status_code=201)
def generate(request: Generate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = learning.selected(db, user.id, request)
    try:
        sources, total = learning.evidence(db, user, docs, request)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Document search unavailable. Try again later.") from exc
    db.close()
    items = learning.generate(request, sources)
    coverage = dict(used=len(sources), total=total)
    with transaction(db):
        docs = learning.selected(db, user.id, request)
        key = library.persist(db, user, request, docs, items, coverage)
    return library.material(db, user, request.kind, key)


@router.get("/{kind}")
def listing(kind: Kind, offset: int = Query(0, ge=0), user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    return library.listing(db, user, kind, offset)


@router.get("/{kind}/{key}")
def detail(kind: Kind, key: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return library.material(db, user, kind, key)


@router.get("/notes/{key}/export")
def export(key: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    note = library.require(db, user, StudyNote, key)
    return PlainTextResponse(note.body, headers={"Content-Disposition": f'attachment; filename="study-{key}.txt"'})


@router.post("/quiz/{key}/attempts", status_code=201)
def submit(key: UUID, data: Attempt, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = library.require(db, user, Quiz, key)
    if not quiz.settings or quiz.settings["kind"] != "quiz":
        raise HTTPException(404, "Quiz not found.")
    questions = quiz.questions
    descriptive = {i for i, q in enumerate(questions) if q.details["format"] == "descriptive"}
    if len(questions) != len(data.answers) or set(data.self_marks) != descriptive:
        raise HTTPException(422, "Answer every question and self-assess descriptive responses.")
    results = []
    for i, (q, answer) in enumerate(zip(questions, data.answers)):
        if i not in descriptive and answer not in q.details["options"]:
            raise HTTPException(422, "Choose a listed option.")
        correct = data.self_marks[i] if i in descriptive else answer == q.answer
        results.append(dict(response=answer, correct=correct, self_assessed=i in descriptive,
                            answer=q.answer, explanation=q.details["explanation"], citation=q.details["citation"]))
    with transaction(db):
        OwnedRepository(db, user).create(QuizAttempt, quiz_id=key, total=len(results),
                                         score=sum(r["correct"] for r in results), responses=results)
    return library.material(db, user, "quiz", key)


def locked_card(db, user, key):
    card = db.scalar(select(Flashcard).where(
        Flashcard.id == key, Flashcard.user_id == user.id, Flashcard.deck_id.is_not(None)
    ).with_for_update())
    if not card:
        raise HTTPException(404, "Flashcard not found.")
    return card


@router.patch("/cards/{key}")
def edit(key: UUID, data: EditCard, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with transaction(db):
        card = locked_card(db, user, key)
        card.front, card.back = data.front, data.back
        card.details = {**card.details, "edited": True}
        card.due_at, card.interval_days = None, 0
    return library.card_data(card)


@router.post("/cards/{key}/review")
def review(key: UUID, data: Review, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with transaction(db):
        card = locked_card(db, user, key)
        now = datetime.now(timezone.utc)
        if card.due_at and card.due_at > now:
            raise HTTPException(409, "This card is already scheduled for later.")
        db.add(CardReview(user_id=user.id, card_id=key, correct=data.correct, created_at=now))
        if data.correct:
            card.right_count += 1
            card.interval_days = min(90, max(1, card.interval_days * 2))
            card.due_at = now + timedelta(days=card.interval_days)
        else:
            card.wrong_count += 1
            card.interval_days = 0
            card.due_at = now + timedelta(minutes=10)
    return library.card_data(card)
