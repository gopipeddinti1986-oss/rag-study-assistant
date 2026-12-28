"""Bound context to recent complete turns. Never hold a transaction over Groq streaming."""
import json
import re
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select, update

from app.database.database import SessionLocal, transaction
from app.database.models import Conversation, Document, Message
from app.repositories.study import OwnedRepository
from app.services import embeddings

MAX_TURNS = 4
# Conservative token bound for byte-level tokenizers, including JSON escapes.
HISTORY_BYTES = 3072


def owned(db, user, key):
    thread = OwnedRepository(db, user).get(Conversation, key)
    if not thread:
        raise HTTPException(404, "Conversation not found.")
    return thread


def validate_scope(db, user, document_id):
    if document_id is None:
        return
    doc = OwnedRepository(db, user).get(Document, document_id)
    if not doc:
        raise HTTPException(404, "Selected document is unavailable. Choose another source.")
    if doc.status != "ready" or doc.embedding_model != embeddings.MODEL_ID:
        raise HTTPException(409, "Wait for indexing or reindex the selected document.")


def describe(thread):
    return dict(id=thread.id, title=thread.title, document_id=thread.document_id,
                revision=thread.revision, created_at=thread.created_at,
                updated_at=thread.updated_at or thread.created_at)


def messages(thread):
    return select(Message).where(Message.conversation_id == thread.id,
                                 Message.user_id == thread.user_id)


def next_position(db, thread):
    last = db.scalar(messages(thread).with_only_columns(func.max(Message.position)))
    return last + 1 if last is not None else 0


def recent(db, thread):
    query = messages(thread).where(Message.position >= thread.history_from)
    newest = db.scalars(query.order_by(Message.position.desc()).limit(MAX_TURNS * 2)).all()
    history = []
    for answer, question in zip(newest[::2], newest[1::2]):
        if answer.role != "assistant" or question.role != "user":
            break
        pair = [{"role": m.role, "content": m.content} for m in (question, answer)]
        if len(json.dumps(pair + history, ensure_ascii=False).encode()) > HISTORY_BYTES:
            break
        history = pair + history
    return history


def search_for(request, history):
    # Use the previous question to disambiguate short references, never as evidence.
    if history and re.search(r"\b(it|its|that|those|they|them|this|these|more|above)\b",
                             request.question, re.I):
        query = request.question + "\n" + history[-2]["content"][:400]
        return request.model_copy(update={"question": query[:4000]})
    return request


def advance(db, owner, key, revision, **values):
    result = db.execute(update(Conversation).where(
        Conversation.id == key, Conversation.user_id == owner, Conversation.revision == revision
    ).values(**values, revision=revision + 1, updated_at=datetime.now(timezone.utc))
        .execution_options(synchronize_session=False))
    if result.rowcount != 1:
        raise HTTPException(409, "Conversation changed. Reopen it before continuing.")


def save_turn(owner, key, revision, position, title, question, answer, citations):
    with SessionLocal() as db, transaction(db):
        fields = {}
        if position == 0 and title == "New conversation":
            fields["title"] = " ".join(question.split())[:80]
        advance(db, owner, key, revision, **fields)
        db.add_all([
            Message(user_id=owner, conversation_id=key, position=position, role="user", content=question),
            Message(user_id=owner, conversation_id=key, position=position + 1, role="assistant",
                    content=answer, citations=citations),
        ])
