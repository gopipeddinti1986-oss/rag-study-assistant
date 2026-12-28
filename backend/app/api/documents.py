import logging
from contextlib import ExitStack
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import get_current_user
from app.database.database import get_db, transaction
from app.database.models import Document, User
from app.jobs.documents import process
from app.services import catalog, extraction, processing, storage, vector_store

router = APIRouter(tags=["Documents"])


@router.post("/upload", status_code=202)
def upload(tasks: BackgroundTasks, file: UploadFile = File(...),
           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    suffix, checksum, size = extraction.validate(file)
    if db.scalar(select(Document.id).where(Document.user_id == user.id, Document.checksum == checksum)):
        raise HTTPException(409, "This document is already in your library. Retry it there if needed.")
    if catalog.owned(db, user, file.filename):
        raise HTTPException(409, "Filename already used. Rename the file or delete the previous document.")
    key = f"{user.id}/{uuid4().hex}{suffix}"
    try:
        kind = storage.backend()
    except storage.StorageError as exc:
        raise HTTPException(503, "Storage is unavailable.") from exc
    doc = Document(user_id=user.id, filename=file.filename, object_key=key,
                   checksum=checksum, storage=kind, status="queued")
    stored = False
    try:
        with transaction(db):
            db.add(doc)
            db.flush()
            stored = True
            try:
                storage.put(kind, key, file.file, extraction.MIME[suffix], size)
            except Exception as exc:
                raise HTTPException(503, "Unable to store the document. Try again.") from exc
    except Exception:
        if stored:
            try:
                storage.remove(kind, key)
            except Exception:
                logging.getLogger(__name__).warning("Check orphaned object %s", key)
        raise
    tasks.add_task(process, doc.id)
    return catalog.describe(doc)


@router.get("/documents")
def documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"documents": catalog.listing(db, user)}


def find(filename, user, db):
    extraction.check_name(filename)
    doc = catalog.owned(db, user, filename)
    if doc is None:
        raise HTTPException(404, "Document not found.")
    if not doc.object_key.startswith(f"{user.id}/"):
        raise HTTPException(404, "Document not found.")
    return doc


@router.post("/documents/{filename}/retry", status_code=202)
def retry(filename: str, tasks: BackgroundTasks, user: User = Depends(get_current_user),
          db: Session = Depends(get_db)):
    doc = find(filename, user, db)
    catalog.transition(db, doc, ["failed", "ready"], "queued")
    tasks.add_task(process, doc.id)
    return catalog.describe(doc)


@router.delete("/documents/{filename}")
def remove(filename: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = find(filename, user, db)
    catalog.transition(db, doc, ["ready", "failed", "delete_failed", "queued"], "deleting")
    try:
        removed = vector_store.delete_user_document(user.email, doc, doc.embedding_model)
        storage.remove(doc.storage, doc.object_key)
        with transaction(db):
            db.delete(doc)
    except Exception as exc:
        db.rollback()
        with transaction(db):
            doc.status = "delete_failed"
            doc.error = "Deletion incomplete. Delete again to finish."
        raise HTTPException(503, "Deletion incomplete. Delete again to finish.") from exc
    return {"message": "Document deleted.", "filename": filename, "removed_chunks": removed}


@router.get("/documents/{filename}/file")
def preview(filename: str, page: int = Query(1, ge=1, le=1000),
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = find(filename, user, db)
    if doc.status != "ready":
        raise HTTPException(409, "Document is not ready.")
    if page > doc.page_count:
        raise HTTPException(404, "Page not found.")
    with ExitStack() as resources:
        try:
            path = resources.enter_context(processing.materialize(doc))
            if path.suffix != ".pdf":
                for number, text in extraction.pages(path):
                    if page == number:
                        return PlainTextResponse(text or "(Empty page)")
                raise HTTPException(404, "Page not found.")
            output = resources.enter_context(path.open("rb"))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(503, "Preview unavailable.") from exc

        cleanup = resources.pop_all()

        def stream():
            with cleanup:
                yield from storage.blocks(output)

        return StreamingResponse(stream(), media_type="application/pdf",
                                 headers={"Content-Disposition": "inline"})
