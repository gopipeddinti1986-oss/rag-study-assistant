# Phase 11 vector storage decision

Keep Chroma active. Prefer pgvector as the next staging candidate, conditional on a native Supabase benchmark, tested migration and separate approval. No hosted extension or production table changed.

## Experiment

The local comparator uses the ten questions from academic.json, k=3, identical cached all-MiniLM-L6-v2 vectors (384 dimensions) and an extractive answer control. Search timings exclude embedding generation, database startup and network transport. One run with two OpenMP threads on Windows gave the following results.

| Measure | Chroma in memory | PostgreSQL via PGlite with pgvector |
| --- | ---: | ---: |
| Insertion including index maintenance | 16.90 ms | 47.68 ms |
| Mean / maximum search | 5.34 / 10.31 ms | 3.65 / 7.14 ms |
| Precision | 83.33% | 83.33% |
| Recall, mean recall@3 and MRR | 1.00 each | 1.00 each |
| Unanswerable rejected | 1/1 | 1/1 |
| Relevant citations | 11/14 | 11/14 |
| Extractive faithfulness | 14/14 | 14/14 |

PGlite runs PostgreSQL in WebAssembly. Both systems received precomputed vectors. The existing Chroma implementation uses cosine candidates and a separate paged BM25 scan. The prototype uses cosine candidates with English full-text reranking, a cosine cutoff of 0.32, and 75/25 weighting. It cannot recover keyword-only results outside its 40 nearest candidates. It creates HNSW cosine and GIN indexes. This tiny fixture does not establish index use or speed at scale.

The prototype checks dimensional mismatch rejection, document and account filters, model identity, filenames, pages, excerpt provenance, cascading deletion, retention of another owner's data and reindex parity. Each page has one passage in this fixture. A real implementation needs a stable chunk ID and position, model version, multiple chunks per page, atomic replacement and owner-scoped joins. Use native PostgreSQL plans and filtered recall checks on a representative corpus before drawing performance conclusions.

## Operations and costs

- Chroma already works with the ingestion and citation paths. It requires durable storage, coordinated backups and a single writer. SQL and vector writes can diverge after a crash. Paid Render compute and a disk would be needed for this design on Render.
- pgvector can keep owner checks, embeddings and chunk metadata in the same transaction and backup. The existing Supabase database reports vector 0.8.2 available but not installed. Each 384-dimensional float32 vector alone is 1,536 bytes before indexes, text and row overhead. Measure growth and query cost against the actual quota. There is no guarantee of free capacity.
- Neither option removes the embedding model's memory requirement. Test the full worker on the target runtime with concurrency and scanned files.
- Before switching, backfill from authorized originals, compare per-document counts and sample citations, run shadow queries and test deletion, restore and cross-user denial. Keep the Chroma volume and rollback switch until verification and approval.

## Repeat

From backend with the project environment active, install requirements-test.txt, run `npm ci --ignore-scripts --prefix evaluation/pgvector`, and use `python -m evaluation.compare` with HF_HUB_OFFLINE=1 and OMP_NUM_THREADS=2 after caching the model. The prototype accepts no hosted database URI.
