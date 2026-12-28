"""Run with python -m evaluation.run from backend. No hosted services required."""
import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter
from uuid import uuid4

from app.services import embeddings, grounding, retriever

DATA = json.loads(Path(__file__).with_name("academic.json").read_text(encoding="utf-8"))
DOCUMENTS = {"course": "course.pdf", "supplement": "supplement.pdf"}


def metadata(page):
    doc = "supplement" if page in DATA["supplement_pages"] else "course"
    return dict(document_id=doc, owner_id=1, filename=DOCUMENTS[doc],
                model=embeddings.MODEL_ID, page=page)


def score(results, k):
    precisions, recalls, hits, reciprocal, rejected = [], [], [], [], []
    all_matches = all_expected = 0
    correct = faithful = citations = 0
    for expected, chunks, claims in results:
        pages = [chunk["page"] for chunk in chunks[:k]]
        matches = set(expected).intersection(pages)
        if expected:
            all_matches += len(matches)
            all_expected += len(expected)
            precisions.append(len(matches) / max(len(pages), 1))
            recalls.append(len(matches) / len(expected))
            hits.append(int(bool(matches)))
            reciprocal.append(next((1 / i for i, page in enumerate(pages, 1) if page in expected), 0))
        else:
            rejected.append(int(not pages))
        for answer, citation in claims:
            if not citation:
                continue
            citations += 1
            page = citation["page"]
            passage = DATA["passages"][page - 1]
            valid = any(c["id"] == citation["source_id"] and c["filename"] == citation["filename"]
                        and ("document_id" not in c or
                             c["document_id"] == citation.get("document_id") == metadata(page)["document_id"]
                             and c["filename"] == metadata(page)["filename"])
                        and c["page"] == page and citation["excerpt"] in c["text"] for c in chunks)
            correct += int(valid and page in expected and citation["excerpt"] in passage)
            faithful += int(valid and answer.strip().removesuffix(f" [{citation['label']}]") in passage)
    return {"precision": mean(precisions), "recall": all_matches / max(1, all_expected), "recall_at_k": mean(recalls),
            "hit_at_k": mean(hits), "mrr": mean(reciprocal),
            "unanswerable_rejected": mean(rejected), "citations": citations,
            "citation_correctness": correct / max(1, citations),
            "extractive_faithfulness": faithful / max(1, citations)}


def benchmark(collection, k=3, use_groq=False):
    results, times, answer_times = [], [], []
    for question, expected in DATA["questions"]:
        start = perf_counter()
        chunks = retriever.search(collection, question, 1, DOCUMENTS, k=k)
        times.append((perf_counter() - start) * 1000)
        start = perf_counter()
        messages, sources = grounding.prepare(question, chunks)
        if use_groq and sources:
            from app.services.llm import ask_llm
            parts = [ask_llm(messages)]
        else:
            parts = [json.dumps(dict(source=key, quote=row["text"], answer=row["text"])) + "\n"
                     for key, row in sources.items()]
        results.append((expected, chunks, list(grounding.verified(parts, sources))))
        answer_times.append((perf_counter() - start) * 1000)
    metrics = score(results, k)
    metrics.update(answer_mode="groq" if use_groq else "extractive", k=k,
                   mean_generation_ms=mean(answer_times), mean_ms=mean(times), max_ms=max(times),
                   model=embeddings.MODEL_ID, questions=len(results))
    return metrics


def run(use_groq=False):
    import chromadb
    from chromadb.config import Settings
    client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
    collection = client.create_collection("academic_" + uuid4().hex, embedding_function=None,
                                          metadata={"hnsw:space": "cosine"})
    try:
        passages = DATA["passages"]
        vectors = embeddings.create_embeddings(passages)
        collection.add(ids=[str(i) for i in range(len(passages))], documents=passages,
                       embeddings=vectors.tolist(),
                       metadatas=[metadata(i + 1) for i in range(len(passages))])
        return benchmark(collection, use_groq=use_groq)
    finally:
        client.delete_collection(collection.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--groq", action="store_true", help="Send only the academic fixtures to Groq")
    print(json.dumps(run(parser.parse_args().groq), indent=2))
