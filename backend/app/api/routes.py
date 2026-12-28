import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import User
from app.repositories.study import history_for
from app.auth.jwt import get_current_user

from app.schemas.ask import AskRequest
from app.services.retriever import retrieve
from app.services.llm import ask_llm, stream_llm, ProviderError
from app.services import grounding
from app.services.chat_service import save_chat

router = APIRouter()


@router.get("/")
def home():
    return {
        "message": "Welcome to RAG Study Assistant API"
    }


UNAVAILABLE = "The answer service is unavailable. Please try again."


def context(request, current_user, db, history=None, search_request=None):
    try:
        chunks = retrieve(search_request or request, current_user, db)
    except Exception as exc:
        raise HTTPException(503, "Document search is unavailable. Please try again.") from exc
    return grounding.prepare(request.question, chunks, history)


def generate(messages, sources, stream):
    if not sources:
        yield grounding.INSUFFICIENT, None
        return
    parts = stream_llm(messages) if stream else [ask_llm(messages)]
    yield from grounding.verified(parts, sources)


@router.post("/ask")
def ask_question(request: AskRequest, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    messages, sources = context(request, current_user, db)
    try:
        results = list(generate(messages, sources, False))
    except ProviderError as exc:
        raise HTTPException(503, UNAVAILABLE) from exc
    answer = "".join(part for part, _ in results)
    save_chat(db, current_user.email, request.question, answer)
    return {"question": request.question, "answer": answer,
            "sources": [source for _, source in results if source]}


@router.post("/ask/stream")
def ask_question_stream(request: AskRequest, db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_user)):
    messages, sources = context(request, current_user, db)

    def persist(answer, citations):
        save_chat(db, current_user.email, request.question, answer)

    return stream_answer(messages, sources, persist)


def stream_answer(messages, sources, persist):
    def events():
        answer, citations = [], []
        try:
            for part, citation in generate(messages, sources, True):
                answer.append(part)
                if citation:
                    citations.append(citation)
                yield f"event: token\ndata: {json.dumps(part)}\n\n"
            persist("".join(answer), citations)
            yield f"event: sources\ndata: {json.dumps(citations)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except HTTPException as exc:
            detail = "Conversation changed. Reopen it before continuing." if exc.status_code == 409 else UNAVAILABLE
            yield f"event: error\ndata: {json.dumps({'detail': detail})}\n\n"
        except Exception:
            yield f"event: error\ndata: {json.dumps({'detail': UNAVAILABLE})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/history")
def get_chat_history(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    limit = max(1, min(limit, 100))
    items = history_for(db, current_user.email, limit)
    return {
        "history": [
            {
                "id": item.id,
                "question": item.question,
                "answer": item.answer,
                "created_at": item.created_at.isoformat(),
            }
            for item in items
        ]
    }
