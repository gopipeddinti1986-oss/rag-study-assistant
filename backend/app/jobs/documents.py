"""Database-backed queue for a single API process. Jobs own their sessions."""
import logging
from threading import Lock

from sqlalchemy import delete, select, update

from app.database.database import SessionLocal, transaction
from app.database.models import Document, DocumentChunk, User
from app.services import embeddings, extraction, processing, vector_store

worker = Lock()
log = logging.getLogger(__name__)


def process(key):
    with worker, SessionLocal() as db:
        with transaction(db):
            claim = db.execute(update(Document).where(
                Document.id == key, Document.status == "queued"
            ).values(status="processing", attempts=Document.attempts + 1))
            if not claim.rowcount:
                return
            doc = db.get(Document, key)
            email = db.get(User, doc.user_id).email
        try:
            if doc.embedding_model != embeddings.MODEL_ID and (doc.embedding_model or doc.page_count):
                vector_store.delete_user_document(email, doc, doc.embedding_model)
            with transaction(db):
                doc.embedding_model = embeddings.MODEL_ID
            count, chunks = processing.index(doc, email)
            with transaction(db):
                db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == key))
                db.add_all(chunks)
                doc.page_count = count
                doc.status = "ready"
        except Exception as exc:
            db.rollback()
            try:
                vector_store.delete_user_document(email, doc, embeddings.MODEL_ID)
            except Exception:
                log.warning("Deferred vector cleanup for document %s", key)
            with transaction(db):
                doc.status = "failed"
                doc.error = (str(exc) if isinstance(exc, extraction.InvalidDocument)
                             else "Processing failed. Check the file and retry.")


def resume():
    # Only at startup, before accepting requests. One API worker per database.
    with SessionLocal() as db, transaction(db):
        db.execute(update(Document).where(Document.status == "processing").values(status="queued"))
        db.execute(update(Document).where(Document.status == "deleting").values(
            status="delete_failed", error="Deletion interrupted. Delete again to finish."))
        return list(db.scalars(select(Document.id).where(Document.status == "queued")))
