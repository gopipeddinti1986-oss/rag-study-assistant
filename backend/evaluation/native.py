"""Run only on an empty disposable loopback PostgreSQL database with vector installed."""
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

if __name__ == "__main__":
    os.environ.update(APP_ENV="test", VECTOR_BACKEND="pgvector", PYTHON_DOTENV_DISABLED="1")
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, text
    from app.database.database import engine, SessionLocal
    from app.database.models import User, Document, DocumentChunk
    from app.services import embeddings, vector_store, learning, retriever, grounding
    from evaluation.run import DATA, DOCUMENTS, metadata, score
    import json
    import psutil
    import time

    if not engine.url.database.startswith("rag_test_vectors") or inspect(engine).get_table_names():
        raise RuntimeError("Requires empty rag_test_vectors")
    command.upgrade(Config("alembic.ini"), "head")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        with conn.connection.cursor() as cursor:
            cursor.execute(Path("ops/pgvector.sql").read_text())
    with SessionLocal() as db:
        for role in ["anon", "authenticated"]:
            assert not db.scalar(text("select has_table_privilege(:r,'public.study_vectors','SELECT,INSERT,UPDATE,DELETE')"), {"r": role})
        student, other = [User(name="Fixture", email=f"{n}@example.org", hashed_password="x") for n in range(2)]
        db.add_all([student, other])
        db.flush()
        docs = {k: Document(id=uuid4(), user_id=student.id, filename=v, object_key=str(uuid4()),
                            embedding_model=embeddings.MODEL_ID, status="processing") for k,v in DOCUMENTS.items()}
        db.add_all(docs.values())
        db.commit()
        for key, doc in docs.items():
            pages = [p for p in range(1,len(DATA["passages"])+1) if metadata(p)["document_id"] == key]
            texts = [DATA["passages"][p-1] for p in pages]
            ids = vector_store.vector_ids(doc.id, len(pages))
            for i in range(0, len(texts), 4):
                batch = texts[i:i+4]
                assert vector_store.store_chunks(batch, embeddings.create_embeddings(batch), doc,
                                                pages[i:i+4], student.email, i) == len(batch)
            db.add_all([DocumentChunk(user_id=student.id, document_id=doc.id, vector_key=v, position=i,
                                      page=pages[i]) for i,v in enumerate(ids)])
            doc.status = "ready"
            db.commit()
        allowed = {str(d.id):d.filename for d in docs.values()}
        db.close()
        engine.dispose()
        idx = vector_store.index_for(db, student)
        cases, elapsed = [], []
        for question, expected in DATA["questions"]:
            start = time.perf_counter()
            rows = retriever.search(idx, question, student.id, allowed, k=3)
            elapsed.append(time.perf_counter() - start)
            for r in rows:
                actual = metadata(r["page"])["document_id"]
                assert r["document_id"] == str(docs[actual].id) and r["text"] == DATA["passages"][r["page"]-1]
                r["document_id"] = actual
            _, sources = grounding.prepare(question, rows)
            lines = [json.dumps(dict(source=k, answer=v["text"], quote=v["text"])) + "\n" for k,v in sources.items()]
            cases.append((expected, rows, list(grounding.verified(lines, sources))))
        metrics = score(cases, 3)
        print(metrics, "mean ms", 1000*sum(elapsed)/len(elapsed), "peak MiB",
              getattr(psutil.Process().memory_info(), "peak_wset", 0)/2**20)
        assert metrics["recall"] >= .95 and metrics["citation_correctness"] >= .84
        assert metrics["unanswerable_rejected"] == 1
        query = DATA["questions"][0][0]
        assert not retriever.search(vector_store.index_for(db, other), query, other.id, allowed)
        assert not retriever.search(idx, query, student.id, allowed, page=3)
        doc = docs["course"]
        rows, n = learning.sample(db, idx, doc, SimpleNamespace(first_page=None), 24)
        assert n == len(rows) and all(r["document_id"] == str(doc.id) for r in rows)
        assert vector_store.delete_user_document(student.email, doc, doc.embedding_model) == n
        assert not retriever.search(idx, query, student.id, {str(doc.id): doc.filename})
        ordered = sorted(rows, key=lambda r: r["order"])
        texts = [row["text"] for row in ordered]
        pages = [row["page"] for row in ordered]
        before = [row["id"] for row in ordered]
        assert vector_store.store_chunks(texts, embeddings.create_embeddings(texts), doc, pages, student.email) == n
        rebuilt, _ = learning.sample(db, idx, doc, SimpleNamespace(first_page=None), 24)
        assert before == [row["id"] for row in sorted(rebuilt, key=lambda r: r["order"])]
        db.delete(doc)
        db.commit()
        assert db.scalar(text("SELECT count(*) FROM study_vectors WHERE document_id=:doc"), {"doc": doc.id}) == 0
        print("Native isolation, reconnect, page, learning sample and deletion passed")
