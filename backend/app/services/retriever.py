from app.services.vector_store import get_user_collection


def retrieve(
    query,
    user_email,
    k=5
):
    """
    Retrieve relevant chunks from the logged-in user's
    ChromaDB collection.
    """

    collection = get_user_collection(user_email)

    results = collection.query(
        query_texts=[query],
        n_results=k
    )

    documents = results.get("documents") or [[]]
    metadatas = results.get("metadatas") or [[]]
    if not documents or not documents[0]:
        return []

    retrieved = []
    for doc, meta in zip(documents[0], metadatas[0] if metadatas else []):
        if not meta:
            continue
        retrieved.append(
            {
                "text": doc,
                "filename": meta["filename"],
                "page": meta["page"]
            }
        )

    return retrieved
