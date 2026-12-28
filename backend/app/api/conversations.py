from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes import context, stream_answer
from app.auth.jwt import get_current_user
from app.database.database import get_db, transaction
from app.database.models import ChatHistory, Conversation, Message, User
from app.repositories.study import OwnedRepository
from app.schemas.ask import AskRequest
from app.schemas.conversation import CreateConversation, UpdateConversation, Turn
from app.services import conversations as chats

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post("", status_code=201)
def create(data: CreateConversation, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with transaction(db):
        chats.validate_scope(db, user, data.document_id)
        original = None
        if data.history_id is not None:
            original = db.scalar(select(ChatHistory).where(
                ChatHistory.id == data.history_id, ChatHistory.user_email == user.email))
            if original is None:
                raise HTTPException(404, "Earlier question not found.")
        title = data.title
        if original and title == "New conversation":
            title = " ".join(original.question.split())[:80] or title
        repo = OwnedRepository(db, user)
        thread = repo.create(Conversation, title=title, document_id=data.document_id,
                             updated_at=datetime.now(timezone.utc))
        if original:
            repo.create(Message, conversation_id=thread.id, role="user", position=0,
                        content=original.question, imported=True)
            repo.create(Message, conversation_id=thread.id, role="assistant", position=1,
                        content=original.answer, citations=[])
    return chats.describe(thread)


@router.get("")
def listing(limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0),
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    activity = func.coalesce(Conversation.updated_at, Conversation.created_at)
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.id)
                      .order_by(activity.desc(), Conversation.id.desc()).offset(offset).limit(limit + 1)).all()
    return {"conversations": [chats.describe(row) for row in rows[:limit]],
            "next_offset": offset + limit if len(rows) > limit else None}


@router.patch("/{key}")
def edit(key: UUID, data: UpdateConversation, user: User = Depends(get_current_user),
         db: Session = Depends(get_db)):
    with transaction(db):
        thread = chats.owned(db, user, key)
        changes = data.model_dump(exclude_unset=True)
        if "document_id" in changes and thread.document_id != data.document_id:
            chats.validate_scope(db, user, data.document_id)
            changes["history_from"] = chats.next_position(db, thread)
        chats.advance(db, user.id, key, thread.revision, **changes)
        db.refresh(thread)
    return chats.describe(thread)


@router.delete("/{key}", status_code=204)
def remove(key: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with transaction(db):
        db.delete(chats.owned(db, user, key))
    return Response(status_code=204)


@router.get("/{key}/messages")
def history(key: UUID, before: int | None = Query(None, ge=0), limit: int = Query(30, ge=1, le=100),
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thread = chats.owned(db, user, key)
    query = chats.messages(thread)
    if before is not None:
        query = query.where(Message.position < before)
    rows = db.scalars(query.order_by(Message.position.desc()).limit(limit + 1)).all()
    return {"conversation": chats.describe(thread),
            "messages": [dict(id=m.id, position=m.position, role=m.role, content=m.content,
                              sources=m.citations or [], created_at=m.created_at)
                         for m in reversed(rows[:limit])],
            "next_before": rows[limit - 1].position if len(rows) > limit else None}


@router.post("/{key}/messages/stream")
def send(key: UUID, data: Turn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thread = chats.owned(db, user, key)
    if data.revision is not None and data.revision != thread.revision:
        raise HTTPException(409, "Conversation changed. Reopen it before continuing.")
    chats.validate_scope(db, user, thread.document_id)
    recent = chats.recent(db, thread)
    request = AskRequest(question=data.question, document_id=thread.document_id)
    messages, sources = context(request, user, db, recent, chats.search_for(request, recent))
    args = user.id, key, thread.revision, chats.next_position(db, thread), thread.title, data.question
    db.close()

    def persist(answer, citations):
        chats.save_turn(*args, answer, citations)

    return stream_answer(messages, sources, persist)
