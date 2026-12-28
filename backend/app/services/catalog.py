"""Document repository. Only the worker uses unscoped primary keys."""
from app.services import embeddings
from sqlalchemy import func, select, update
from fastapi import HTTPException

from app.database.models import Document, DocumentChunk


def owned(db, user, name):
    return db.scalar(select(Document).where(Document.user_id == user.id, Document.filename == name))


def listing(db, user):
    query = (select(Document, func.count(DocumentChunk.id))
             .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
             .where(Document.user_id == user.id).group_by(Document.id)
             .order_by(Document.created_at.desc()))
    return [describe(doc, count) for doc, count in db.execute(query)]


def describe(doc, count=0):
    return {"id": str(doc.id), "filename": doc.filename, "status": doc.status,
            "needs_reindex": doc.status == "ready" and doc.embedding_model != embeddings.MODEL_ID,
            "attempts": doc.attempts, "error": doc.error, "pages": doc.page_count, "chunks": count}


def transition(db, doc, allowed, target):
    changed = db.execute(update(Document).where(
        Document.id == doc.id, Document.user_id == doc.user_id, Document.status.in_(allowed)
    ).values(status=target, error=None).execution_options(synchronize_session=False))
    if not changed.rowcount:
        raise HTTPException(409, "Document is busy or has changed. Refresh and try again.")
    db.commit()
    db.refresh(doc)
