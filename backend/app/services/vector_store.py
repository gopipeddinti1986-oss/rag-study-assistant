import hashlib
import os
from functools import lru_cache

from app.config import CHROMA_DIR
from app.services.embeddings import MODEL_ID

BACKEND = os.getenv("VECTOR_BACKEND", "chroma")
if BACKEND not in {"chroma", "pgvector"}:
    raise RuntimeError("Invalid vector backend")


def index_for(db, user):
    if BACKEND == "pgvector":
        from app.services.pg_vectors import Index
        return Index(db, user.id)
    return get_user_collection(user.email)


@lru_cache(maxsize=1)
def get_client():
    import chromadb
    from chromadb.config import Settings
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_DIR), settings=Settings(anonymized_telemetry=False))


def get_user_collection(email, model=MODEL_ID):
    owner = hashlib.sha256(email.strip().encode()).hexdigest()[:32]
    if model is None:
        return get_client().get_or_create_collection(name="user_" + owner)
    namespace = hashlib.sha256(model.encode()).hexdigest()[:16]
    return get_client().get_or_create_collection(
        name=f"study_{owner}_{namespace}", embedding_function=None,
        metadata={"hnsw:space": "cosine", "embedding_model": model})


def vector_ids(document_id, count, offset=0):
    return [f"{document_id}_{i}" for i in range(offset, offset + count)]


def store_chunks(chunks, vectors, doc, pages, email, offset=0):
    if BACKEND == "pgvector":
        from app.services.pg_vectors import write
        return write(doc, vector_ids(doc.id, len(chunks), offset), chunks, vectors, offset)
    collection = get_user_collection(email)
    if offset == 0:
        collection.delete(where={"document_id": str(doc.id)})
    ids = vector_ids(doc.id, len(chunks), offset)
    metadata = [dict(filename=doc.filename, page=page, position=i + offset,
                     document_id=str(doc.id), owner_id=doc.user_id, model=MODEL_ID,
                     dimensions=len(vector)) for i, (page, vector) in enumerate(zip(pages, vectors))]
    collection.add(ids=ids, documents=chunks, embeddings=vectors.tolist(), metadatas=metadata)
    return len(ids)


def delete_user_document(email, doc, model):
    if BACKEND == "pgvector":
        from app.services.pg_vectors import clear
        return clear(doc)
    collection = get_user_collection(email, model)
    where = {"filename": doc.filename} if model is None else {"document_id": str(doc.id)}
    ids = collection.get(where=where, include=[])["ids"]
    if ids:
        collection.delete(where=where)
    return len(ids)
