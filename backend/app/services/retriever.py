"""Cosine search plus independent lexical candidates, with optional diversity reranking."""
import heapq
import math
import os
import re
from collections import Counter

import numpy as np
from sqlalchemy import select

from app.database.models import Document
from app.services import embeddings, vector_store
from app.services.pg_vectors import Index

TOP_K = int(os.getenv("RAG_TOP_K", "5"))
THRESHOLD = float(os.getenv("RAG_MIN_SIMILARITY", "0.32"))
RERANK = os.getenv("RAG_RERANK", "false").lower() == "true"
if not 1 <= TOP_K <= 20 or not 0 <= THRESHOLD <= 1:
    raise ValueError("Invalid retrieval configuration")

STOP = set("a an the and or in on for to with of do does how which what is are when why from".split())


def terms(text):
    return re.findall(r"\w+", text.casefold())


def lexical(collection, where, question, limit):
    """Keep only matching term counts while paging through this user's eligible chunks."""
    query = set(terms(question)) - STOP
    if not query:
        return {}
    hits = []
    frequency = Counter()
    total = count = 0
    while True:
        batch = collection.get(where=where, limit=128, offset=count, include=["documents"])
        for key, text in zip(batch["ids"], batch["documents"]):
            words = terms(text)
            count += 1
            total += len(words)
            match = Counter(t for t in words if t in query)
            if match:
                hits.append((key, match, len(words)))
                frequency.update(match.keys())
        if len(batch["ids"]) < 128:
            break
    if not hits:
        return {}
    average = total / count
    scores = {}
    for key, match, length in hits:
        penalty = 1.2 * (0.25 + 0.75 * length / average)
        scores[key] = sum(math.log(1 + (count - frequency[t] + 0.5) / (frequency[t] + 0.5))
                          * n * 2.2 / (n + penalty) for t, n in match.items())
    return {key: scores[key] for key in heapq.nlargest(limit, scores, key=scores.get)}


def rank(candidates, k, rerank):
    selected = []
    seen = set()
    for item in candidates:
        item["_terms"] = set(terms(item["text"]))

    def relevance(item):
        penalty = 0
        if rerank:
            a = item["_terms"]
            penalty = max((len(a & b["_terms"]) / max(1, len(a | b["_terms"]))
                           for b in selected), default=0)
        return item["score"] - 0.25 * penalty, item["id"]

    while candidates and len(selected) < k:
        best = max(candidates, key=relevance)
        candidates.remove(best)
        if best["text"] not in seen:
            selected.append(best)
            seen.add(best["text"])
    for item in selected:
        item.pop("_terms")
    return selected


def search(collection, question, owner, documents, page=None, k=TOP_K,
           threshold=THRESHOLD, rerank=RERANK):
    if not documents:
        return []
    filters = [{"owner_id": owner}, {"document_id": {"$in": list(documents)}},
               {"model": embeddings.MODEL_ID}]
    if page is not None:
        filters.append({"page": page})
    where = {"$and": filters}
    query = embeddings.create_embeddings([question])[0]
    pool = max(k * 4, 12)
    if isinstance(collection, Index):
        if collection.owner != owner:
            return []
        rows = collection.search(query, set(terms(question)) - STOP, documents, page, threshold, pool)
        return rank(rows, k, rerank)
    dense = collection.query(query_embeddings=[query.tolist()], where=where,
                             n_results=pool, include=["distances"])
    sparse = lexical(collection, where, question, pool)
    keys = sorted(set(dense["ids"][0]) | set(sparse))
    if not keys:
        return []
    result = collection.get(ids=keys, where=where, include=["documents", "metadatas", "embeddings"])
    candidates = []
    maximum = max(sparse.values(), default=1)
    for key, text, meta, vector in zip(result["ids"], result["documents"], result["metadatas"],
                                       result["embeddings"]):
        if (meta["owner_id"] != owner or meta["model"] != embeddings.MODEL_ID
                or documents.get(meta["document_id"]) != meta["filename"]
                or (page is not None and meta["page"] != page)):
            continue
        similarity = float(np.dot(query, vector))
        if not math.isfinite(similarity) or similarity < threshold:
            continue
        candidates.append(dict(id=key, text=text, document_id=meta["document_id"], filename=meta["filename"], page=meta["page"],
                               score=0.75 * similarity + 0.25 * sparse.get(key, 0) / maximum))
        candidates[-1]["_cosine"] = similarity
    # Drop weak topical matches when there is much stronger evidence. Cap the
    # relative floor so a very close match doesn't crowd out supporting sources.
    floor = min(0.50, 0.70 * max((c["_cosine"] for c in candidates), default=0))
    return rank([c for c in candidates if c.pop("_cosine") >= floor], k, rerank)


def retrieve(request, user, db):
    statement = select(Document.id, Document.filename).where(
        Document.user_id == user.id, Document.status == "ready",
        Document.embedding_model == embeddings.MODEL_ID)
    if request.document_id:
        statement = statement.where(Document.id == request.document_id)
    documents = {str(key): name for key, name in db.execute(statement)}
    if not documents:
        return []
    return search(vector_store.index_for(db, user), request.question,
                  user.id, documents, request.page, request.top_k or TOP_K)
