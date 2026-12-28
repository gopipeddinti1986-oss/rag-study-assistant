"""Exact cosine search plus PostgreSQL text ranking over an owner's eligible chunks."""
from uuid import UUID

from sqlalchemy import text

from app.database.database import engine
from app.services.embeddings import MODEL_ID


def write(doc, ids, bodies, vectors, offset):
    rows = [dict(owner=doc.user_id, doc=doc.id, key=key, model=MODEL_ID,
                 body=body, embedding=str(vector.tolist()))
            for key, body, vector in zip(ids, bodies, vectors, strict=True)]
    with engine.begin() as conn:
        if offset == 0:
            clear(doc, conn)
        conn.execute(text("""
            INSERT INTO public.study_vectors(user_id,document_id,vector_key,model,body,embedding)
            VALUES (:owner,:doc,:key,:model,:body,:embedding)
        """), rows)
    return len(rows)


def clear(doc, conn=None):
    if conn is None:
        with engine.begin() as session:
            return clear(doc, session)
    return conn.execute(text("""
        DELETE FROM public.study_vectors WHERE user_id=:owner AND document_id=:doc
    """), dict(owner=doc.user_id, doc=doc.id)).rowcount


# Only fully published chunk metadata is visible. A partial batch cannot serve answers.
JOIN = """
    FROM public.study_vectors v
    JOIN public.documents d ON d.user_id=v.user_id AND d.id=v.document_id
    JOIN public.document_chunks c ON c.user_id=v.user_id AND c.document_id=v.document_id
        AND c.vector_key=v.vector_key
    WHERE v.user_id=:owner AND v.model=:model AND d.embedding_model=v.model
      AND d.status='ready' AND v.document_id=ANY(CAST(:docs AS uuid[]))
"""


class Index:
    def __init__(self, db, owner):
        self.db = db
        self.owner = owner

    def sample(self, doc, keys):
        rows = self.db.execute(text("""
            SELECT v.vector_key, v.body, c.page, d.filename
        """ + JOIN + " AND v.vector_key=ANY(CAST(:keys AS text[]))"),
            dict(owner=self.owner, model=MODEL_ID, docs=[doc.id], keys=list(keys))).all()
        return dict(ids=[r.vector_key for r in rows], documents=[r.body for r in rows],
                    metadatas=[dict(owner_id=self.owner, document_id=str(doc.id), model=MODEL_ID,
                                    filename=r.filename, page=r.page) for r in rows])

    def search(self, query, words, documents, page, threshold, limit):
        # Exact filtered search avoids ANN filtering underfill on small private libraries.
        stmt = text("""
            WITH hits AS (
                SELECT v.vector_key AS id, d.filename, c.page, v.body AS text,
                       CAST(d.id AS text) AS document_id,
                       1 - (v.embedding <=> CAST(:query AS vector)) AS similarity,
                       ts_rank_cd(to_tsvector('english',v.body),
                                  to_tsquery('english',:words)) AS lexical
            """ + JOIN + (" AND c.page=:page" if page is not None else "") + """
            ), eligible AS (
                SELECT *, max(similarity) OVER () AS best, max(lexical) OVER () AS peak
                FROM hits WHERE similarity >= :threshold
            )
            SELECT id, filename, page, text, document_id,
                   0.75*similarity + 0.25*coalesce(lexical/nullif(peak,0),0) AS score
            FROM eligible WHERE similarity >= least(0.5,0.7*best)
            ORDER BY score DESC, id LIMIT :limit
        """)
        args = dict(query=str(query.tolist()), owner=self.owner, model=MODEL_ID,
                    docs=[UUID(key) for key in documents], page=page, threshold=threshold,
                    words=" | ".join(sorted(words)[:64]), limit=limit)
        return [dict(row) for row in self.db.execute(stmt, args).mappings()
                if documents.get(row.document_id) == row.filename]
