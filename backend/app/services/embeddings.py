from functools import lru_cache

@lru_cache(maxsize=1)
def get_model():
    """Load the embedding model on the first document upload."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer("all-MiniLM-L6-v2")


def create_embeddings(chunks):
    """
    Convert text chunks into vector embeddings.
    """

    embeddings = get_model().encode(chunks)

    return embeddings
