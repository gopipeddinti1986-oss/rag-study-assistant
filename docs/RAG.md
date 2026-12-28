# Retrieval and answer generation

## Choice of vector store

Chroma is the primary production vector store for this single-worker release. Keep CHROMA_DIR on a durable private volume. It preserves the existing local indexing design, supports independent collections by account and embedding model and lets this project exercise real cosine retrieval without external services.

| Consideration | Chroma | PostgreSQL with pgvector |
| --- | --- | --- |
| Ownership | SQL allowlist, private collection and vector metadata filters | A SQL join can enforce ownership and readiness in the same query |
| Deployment | Persistent disk and one writer process | Database extension, vector schema, indexes and backfill |
| Consistency | Separate SQL and vector writes, recover by reindexing | Can commit chunk metadata and embeddings in one transaction |
| Hybrid search | Current BM25 implementation scans eligible chunks in pages of 128 | Could combine SQL full-text search with vector ranking |

See the [Phase 11 comparison](VECTOR_STORAGE_COMPARISON.md) for isolated measurements. The BM25 scan is linear in eligible chunks and keeps matching term counts in memory. Measure concurrent retrieval before scaling. Keep Chroma on durable storage pending a native pgvector trial.

## Upgrade and configuration

Back up the database, storage and Chroma directory. Follow [database setup](DATABASE.md), install backend requirements, and run `python -m alembic upgrade head` and `python -m alembic check` in staging. Revision 0005 records the embedding model on each document. Reindex earlier documents from their originals in the dashboard. Existing records without a matching model are excluded from search. The old vectors are removed during reindexing. Keep a backup for rollback.

- EMBEDDING_MODEL defaults to sentence-transformers/all-MiniLM-L6-v2. Set EMBEDDING_REVISION to a fixed model commit in production. Changing either creates a new collection namespace. Restart and reindex all documents. A replacement must support fast tokenizer offsets and normalized sentence embeddings.
- CHUNK_TOKENS defaults to 220 and CHUNK_OVERLAP to 32. Both use embedding tokenizer units. Each extracted page is normalized independently. Splits prefer paragraphs, lines, sentence boundaries and words, then fall back to token boundaries. Chunk overlap never crosses a page. Model capacity caps the configured size. EMBEDDING_BATCH_SIZE defaults to 32.
- RAG_TOP_K defaults to 5. Both ask endpoints accept question and optional document_id, page and top_k (1–20). Only ready documents of the requesting account and configured model can contribute evidence. The vector query repeats owner, model, document and optional page filters. The server checks returned metadata before ranking.
- Semantic and lexical candidate lists are unioned. Normalized cosine below RAG_MIN_SIMILARITY (default 0.32) is discarded. Ranking uses 75% cosine and 25% BM25 normalized by the strongest matching candidate. RAG_RERANK=true subtracts a diversity penalty based on word overlap with prior selections. Identical passages are deduplicated.
- GROQ_MODEL selects the generator. RAG_CONTEXT_BYTES defaults to 12000 UTF-8 bytes for serialized passages. The question is separately limited to 4000 characters. Generation is capped at 900 output tokens. A 30-second SDK timeout and one retry bound individual provider attempts.
- Retrieved text is untrusted JSON data. The system prompt asks for one supported statement per JSON line. The API accepts only labels in the supplied context and contiguous quotations of up to 500 characters found there. The server supplies source_id, label, filename, page and excerpt. A quote match establishes provenance. It cannot establish that a paraphrase follows logically from the quote.
- Streaming emits a token event per verified statement, then sources and done. Errors omit provider details and incomplete streams are not saved as successful history. Insufficient evidence returns an explicit message with empty citations. Missing retrieval evidence avoids the provider entirely.

## Evaluation

From backend, run `python -m evaluation.run` for an isolated in-memory Chroma collection and the configured Sentence Transformer. The ten questions in [academic.json](../backend/evaluation/academic.json) include two multi-passage questions and one unanswerable question. Expected passage numbers are one-based. No private uploads or production databases participate.

Run `python -m evaluation.run --groq` only for a separately authorized provider evaluation. It sends the academic fixtures to Groq and may use quota. For offline regression tests, cache the model first, set HF_HUB_OFFLINE=1 and RUN_RAG_EVAL=1, then run `python -m pytest tests -q`.

Precision averages the fraction of returned passages that were expected. Recall counts recovered expected passages across all answerable questions. Recall@3 averages per-question recall. Hit@3 and MRR measure whether and at what rank the first match appeared. Empty answerable results score zero. Rejection is reported separately on the unanswerable control.

Citation correctness requires a matching source ID, file, page, quote and expected passage. Extractive faithfulness checks exact claim containment in the cited reference passage. The offline generator copies the retrieved passages to exercise the citation pipeline, so its faithfulness score is a control. The metric penalizes valid paraphrases and should be paired with human claim review for live answers. Retrieval latency excludes indexing, cold model initialization and generation.

### Local baseline

Measured with MiniLM snapshot `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, Sentence Transformers 5.7.0, Chroma 1.5.9 and two OpenMP threads. This small set is a regression check, not a production quality estimate.

| Metric | Measured |
| --- | --- |
| Precision at 3, averaged over answerable questions | 83.33% |
| Recall across labeled passages | 11/11 |
| Mean recall@3, hit@3 and MRR | 1.00 each |
| Unanswerable questions rejected | 1/1 |
| Relevant, correctly attributed extractive citations | 11/14 |
| Exact extractive claim containment | 14/14 |
| Mean and maximum retrieval latency | 21.35 ms and 27.09 ms |

Three extra passages were retrieved. The extractive control cited every returned passage, including these extra results. Live Groq faithfulness and latency remain unmeasured.
