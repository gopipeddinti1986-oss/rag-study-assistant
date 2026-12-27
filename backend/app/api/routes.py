from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from pathlib import Path
from datetime import timezone
import json
import fitz
from fastapi.responses import FileResponse, StreamingResponse

from app.database.database import get_db
from app.database.models import ChatHistory, User
from app.auth.jwt import get_current_user

from app.models.ask import AskRequest
from app.services.text_splitter import split_text
from app.services.embeddings import create_embeddings
from app.services.vector_store import store_chunks
from app.services.retriever import retrieve
from app.services.llm import ask_llm, stream_llm
from app.services.chat_service import save_chat
from app.services.vector_store import list_user_documents, delete_user_document
from app.config import UPLOAD_DIR

router = APIRouter()

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


@router.get("/")
def home():
    return {
        "message": "Welcome to RAG Study Assistant API"
    }


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    filename = Path((file.filename or "document.pdf").replace("\\", "/")).name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    contents = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF must be 25 MB or smaller.")
    if not contents.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")

    user_upload_dir = UPLOAD_DIR / str(current_user.id)
    user_upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_upload_dir / filename
    try:
        with fitz.open(stream=contents, filetype="pdf") as doc:
            page_count = len(doc)
            page_texts = [page.get_text() for page in doc]
    except fitz.FileDataError as exc:
        raise HTTPException(status_code=400, detail="The PDF could not be read.") from exc

    text = "\n".join(page_texts)
    chunks = []
    pages = []
    for page_number, page_text in enumerate(page_texts, start=1):
        page_chunks = split_text(page_text)
        chunks.extend(page_chunks)
        pages.extend([page_number] * len(page_chunks))
    if not chunks:
        raise HTTPException(status_code=422, detail="No readable text was found in this PDF.")
    embeddings = create_embeddings(chunks)
    stored_chunks = store_chunks(chunks, embeddings, filename, pages, current_user.email)
    file_path.write_bytes(contents)

    return {
        "message": "File uploaded successfully",
        "filename": filename,
        "pages": page_count,
        "characters": len(text),
        "chunks": len(chunks),
        "stored_chunks": stored_chunks,
    }


@router.post("/ask")
def ask_question(
    request: AskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    chunks = retrieve(
        request.question,
        current_user.email
    )

    if not chunks:
        raise HTTPException(status_code=404, detail="No uploaded documents found. Upload a text PDF first.")

    context = "\n\n".join(
        chunk["text"] for chunk in chunks
    )

    prompt = f"""
You are a helpful study assistant.

Answer ONLY using the context below.

Context:
{context}

Question:
{request.question}
"""

    answer = ask_llm(prompt)


    save_chat(
        db=db,
        user_email=current_user.email,
        question=request.question,
        answer=answer
    )

    return {
        "question": request.question,
        "answer": answer,
        "sources": [
            {
                "filename": chunk["filename"],
                "page": chunk["page"]
            }
            for chunk in chunks
        ]
    }


@router.post("/ask/stream")
def ask_question_stream(
    request: AskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    chunks = retrieve(request.question, current_user.email)
    if not chunks:
        raise HTTPException(status_code=404, detail="No uploaded documents found. Upload a text PDF first.")

    context = "\n\n".join(chunk["text"] for chunk in chunks)
    prompt = f"""You are a helpful study assistant. Answer only from the supplied context. If the answer is not present, say so.

Context:
{context}

Question:
{request.question}
"""
    sources = [{"filename": chunk["filename"], "page": chunk["page"]} for chunk in chunks]

    def events():
        answer_parts = []
        yield f"event: sources\ndata: {json.dumps(sources, ensure_ascii=False)}\n\n"
        try:
            for token in stream_llm(prompt):
                answer_parts.append(token)
                yield f"event: token\ndata: {json.dumps(token, ensure_ascii=False)}\n\n"
            save_chat(db, current_user.email, request.question, "".join(answer_parts))
            yield "event: done\ndata: {}\n\n"
        except Exception as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else "The AI service could not finish the response."
            yield f"event: error\ndata: {json.dumps({'detail': detail})}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/documents")
def get_documents(current_user: User = Depends(get_current_user)):
    return {"documents": list_user_documents(current_user.email)}


@router.delete("/documents/{filename}")
def remove_document(filename: str, current_user: User = Depends(get_current_user)):
    removed_chunks = delete_user_document(current_user.email, filename)
    if not removed_chunks:
        raise HTTPException(status_code=404, detail="Document not found.")
    user_file = UPLOAD_DIR / str(current_user.id) / Path(filename).name
    user_file.unlink(missing_ok=True)
    return {"message": "Document deleted.", "filename": filename, "removed_chunks": removed_chunks}


@router.get("/documents/{filename}/file")
def preview_document(filename: str, current_user: User = Depends(get_current_user)):
    safe_filename = Path(filename.replace("\\", "/")).name
    user_file = UPLOAD_DIR / str(current_user.id) / safe_filename
    if not user_file.is_file():
        raise HTTPException(status_code=404, detail="Document file not found.")
    return FileResponse(user_file, media_type="application/pdf", headers={"Content-Disposition": "inline"})


@router.get("/history")
def get_chat_history(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    limit = max(1, min(limit, 100))
    items = (
        db.query(ChatHistory)
        .filter(ChatHistory.user_email == current_user.email)
        .order_by(ChatHistory.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "history": [
            {
                "id": item.id,
                "question": item.question,
                "answer": item.answer,
                "created_at": item.created_at.replace(tzinfo=timezone.utc).isoformat(),
            }
            for item in items
        ]
    }
