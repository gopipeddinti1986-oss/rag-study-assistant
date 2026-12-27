import hashlib

import chromadb
from app.config import CHROMA_DIR

# Create persistent database
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
client = chromadb.PersistentClient(path=str(CHROMA_DIR))


def get_user_collection(user_email: str):
    """
    Create or load a ChromaDB collection for a specific user.
    """

    collection_name = "user_" + hashlib.sha256(user_email.strip().encode()).hexdigest()[:32]

    return client.get_or_create_collection(
        name=collection_name
    )


def store_chunks(
    chunks,
    embeddings,
    filename,
    pages,
    user_email
):
    """
    Store chunks in the user's personal collection.
    """

    collection = get_user_collection(user_email)

    safe_filename_key = hashlib.sha256(filename.encode("utf-8")).hexdigest()[:16]
    ids = [
        f"{safe_filename_key}_{i}"
        for i in range(len(chunks))
    ]

    metadata = []

    for page in pages:
        metadata.append({
            "filename": filename,
            "page": page
        })

    # Replacing a shorter document must remove any stale trailing chunks.
    collection.delete(where={"filename": filename})
    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=embeddings.tolist(),
        metadatas=metadata
    )

    return len(chunks)


def list_user_documents(user_email: str):
    collection = get_user_collection(user_email)
    stored = collection.get(include=["metadatas"])
    documents = {}
    for metadata in stored.get("metadatas", []):
        if not metadata:
            continue
        name = metadata.get("filename")
        if name:
            summary = documents.setdefault(name, {"filename": name, "chunks": 0})
            summary["chunks"] += 1
    return sorted(documents.values(), key=lambda item: item["filename"].casefold())


def delete_user_document(user_email: str, filename: str):
    collection = get_user_collection(user_email)
    existing = collection.get(where={"filename": filename}, include=[])
    ids = existing.get("ids", [])
    if ids:
        collection.delete(ids=ids)
    return len(ids)
