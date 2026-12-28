# Release candidate architecture

The Phase 1 [snapshot](CURRENT_ARCHITECTURE.md) and sprint notes describe earlier versions. The following describes the working tree through migration 0009. See the [release decision](PRODUCTION_READINESS.md) for verification status.

## Request flow

1. Vercel serves a Vite React SPA with client-side routing. Axios calls the FastAPI origin compiled into VITE_API_URL. Chat uses fetch and server-sent events. The browser keeps the bearer token in sessionStorage.
2. FastAPI validates JWT claims and the database session version. Argon2id protects new passwords. Logout and password resets invalidate earlier sessions. The API uses explicit CORS origins, process-local limits and owner-scoped SQL queries.
3. Upload validates a multipart document and creates a queued database entry and private object. One in-process worker handles ingestion. It materializes a temporary copy, extracts text with page metadata, uses Tesseract for scanned PDFs, and embeds overlapping chunks in batches. Startup recovers queued and interrupted processing.
4. Chroma stores text and vectors in per-account, per-model collections. Retrieval filters by owner, model, ready documents and optional source. It combines cosine similarity with a paged lexical scan and optional diversity ranking.
5. Groq receives bounded passages and conversation context. The server validates quoted text and source labels before streaming claims. Excerpt matching alone cannot establish factual entailment. Successful conversation turns persist both messages and citations with revision checks.
6. Generated materials pass schema and excerpt validation. Quiz attempts, flashcard schedules and review events drive owner-specific [analytics](DATABASE.md#learning-analytics).

## State and recovery

| Boundary | Contents | Operational requirement |
| --- | --- | --- |
| PostgreSQL | Accounts, sessions, catalog, chunks, history, learning records | Alembic, encrypted connection, tested backups |
| Private Supabase Storage | Production originals | Backend-only access and separate recovery copy |
| Chroma | Passage text, metadata and embeddings | Persistent writable disk with one process, backup or rebuild from originals |
| Local development | SQLite, local files and Chroma | Keep separate from test and production data |

The SQL transaction does not span object storage or Chroma. Reconcile missing objects, failed deletes and partial indexes after interruption. Removing a source does not erase earlier messages, quotes or generated materials. See the [deployment guide](DEPLOYMENT_GUIDE.md).
