"""Compare isolated stores with identical cached MiniLM vectors and question set."""
import json
import os
from pathlib import Path
import statistics
import subprocess
from time import perf_counter

import chromadb
from chromadb.config import Settings
import psutil

from app.services import embeddings, retriever, grounding
from evaluation.run import DATA, DOCUMENTS, metadata, score


def benchmark():
    process = psutil.Process()
    start = perf_counter()
    embeddings.get_model()
    print("Model load seconds, process RSS MiB", perf_counter()-start, process.memory_info().rss/2**20)
    passages, questions = DATA["passages"], DATA["questions"]
    vectors = embeddings.create_embeddings(passages)
    queries = embeddings.create_embeddings([q for q, _ in questions])
    assert vectors.shape == (len(passages), 384)
    db = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
    coll = db.create_collection("phase11", embedding_function=None, metadata={"hnsw:space": "cosine"})
    start = perf_counter()
    coll.add(ids=[f"course:{i+1}" for i in range(len(passages))], documents=passages, embeddings=vectors,
             metadatas=[metadata(i+1) for i in range(len(passages))])
    baseline = dict(results=[], times=[], index_ms=1000*(perf_counter()-start))
    from unittest.mock import patch
    for i, (question, _) in enumerate(questions):
        with patch.object(embeddings, "create_embeddings", return_value=queries[i:i+1]):
            start = perf_counter()
            rows = retriever.search(coll, question, 1, DOCUMENTS, k=3)
            baseline["times"].append(1000*(perf_counter()-start))
            baseline["results"].append(rows)
    payload = dict(DATA, vectors=vectors.tolist(), queries=queries.tolist(), model=embeddings.MODEL_ID)
    pg = subprocess.run(["node", str(Path(__file__).parent / "pgvector" / "compare.mjs")],
                        input=json.dumps(payload), capture_output=True, text=True, timeout=120,
                        env={k: v for k, v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","TEMP","TMP"}})
    if pg.returncode:
        raise RuntimeError(pg.stderr[-800:])
    for name, result in [("Chroma", baseline), ("PGlite", json.loads(pg.stdout))]:
        cases = []
        for (q, expected), rows in zip(questions, result["results"], strict=True):
            _, sources = grounding.prepare(q, rows)
            lines = [json.dumps(dict(source=k, quote=v["text"], answer=v["text"])) + "\n"
                     for k, v in sources.items()]
            cases.append((expected, rows, list(grounding.verified(lines, sources))))
        print(name, score(cases, 3), "index ms", result["index_ms"], "mean search ms",
              statistics.mean(result["times"]), "max", max(result["times"]))
    print("Process peak MiB", getattr(process.memory_info(), "peak_wset", process.memory_info().rss)/2**20)


if __name__ == "__main__":
    benchmark()
