# RAG Study Assistant

See [Phase 11 production remediation](docs/PRODUCTION_REMEDIATION.md) for urgent access restrictions, local migration 0009, hosting constraints and the approval sequence.

**Release on hold.** Read the [final audit](docs/FINAL_AUDIT.md), [release gates](docs/PRODUCTION_READINESS.md), [test evidence](docs/TEST_RESULTS.md) and [deployment guide](docs/DEPLOYMENT_GUIDE.md). The hosted version predates this checkout. Render follows main automatically.

A multi-user study workspace for uploading study documents, asking questions grounded in their content, and reviewing recent answers. The application uses a React frontend, FastAPI API, SQLite and Chroma by default for development, PostgreSQL and pgvector for the release candidate, MiniLM embeddings, and Groq for answer generation.

## Features

- Argon2id password hashing, revocable JWT sessions and email recovery. See [Authentication setup](docs/SECURITY.md).
- PDF, DOCX, PPTX and UTF-8 TXT uploads up to 25 MiB with private Supabase Storage, OCR and retryable indexing. See [Document setup](docs/DOCUMENTS.md).
- Page-aware token chunking, Sentence Transformers, hybrid search and optional diversity reranking. See [retrieval setup and evaluation](docs/RAG.md).
- Grounded answers with verified excerpts, source identifiers, filenames and page numbers
- [Persistent study conversations](docs/CONVERSATIONS.md) with source selection, paginated transcripts, streaming replies and saved citations
- Per-user document list and delete actions
- [Learning tools](docs/LEARNING_TOOLS.md) for chapter summaries, quizzes, spaced repetition, exportable notes and exam practice
- Account-specific analytics with UTC filters and paginated study activity
- Environment-based backend settings and frontend API URL

## Requirements

- Python 3.11 or newer
- Node.js 22.12 or newer in the 22.x series for the frontend and Vitest
- A Groq API key for generated answers and materials, Tesseract with language data for scanned PDFs, and space for the embedding model cache

## Run locally

1. Configure the backend:

   ```powershell
   cd backend
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   # Set GROQ_API_KEY and replace SECRET_KEY in .env
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m alembic upgrade head  # fresh database only, see docs/DATABASE.md for existing data
   uvicorn app.main:app --reload
   ```

2. In a second terminal, configure and start the frontend:

   ```powershell
   cd frontend
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   npm ci
   npm run dev
   ```

The UI runs at `http://localhost:5173`; the API and OpenAPI docs run at `http://127.0.0.1:8000` and `/docs`.

## Configuration

Backend settings are read from `backend/.env` or the process environment. See [backend/.env.example](backend/.env.example). Set `CORS_ORIGINS` to a comma-separated list of exact frontend origins. The frontend reads `VITE_API_URL` from `frontend/.env` at build time.

Never commit `.env` files or production credentials. The built-in JWT key fallback is for local development only; set a unique `SECRET_KEY` for every deployment.

## API

See the [API reference](docs/API_Documentation.md) and [architecture](docs/Architecture.md).

| Method | Route | Auth | Purpose |
| --- | --- | --- | --- |
| POST | `/auth/signup` | No | Create an account |
| POST | `/auth/login` | No | Get a bearer token |
| POST | `/auth/forgot-password` | No | Request a reset email |
| POST | `/auth/reset-password` | Reset link | Replace password and revoke sessions |
| POST | `/auth/logout` | Yes | Revoke all access tokens for this account |
| PATCH | `/auth/me` | Yes | Update display name |
| POST | `/learning/generate` | Yes | Create and save study material from selected documents |
| GET | `/learning/{kind}` | Yes | List generated materials for the account |
| POST | `/upload` | Yes | Queue a document for indexing (202) |
| POST, GET | `/conversations` | Yes | Create or list study chats |
| PATCH, DELETE | `/conversations/{id}` | Yes | Update or remove a chat |
| GET | `/conversations/{id}/messages` | Yes | Read earlier messages and citations |
| POST | `/conversations/{id}/messages/stream` | Yes | Continue a conversation |
| POST | `/ask` | Yes | Ask a question against the account's documents |
| POST | `/ask/stream` | Yes | Stream an answer with source pages |
| GET | `/documents` | Yes | List the current user’s files, statuses and errors |
| DELETE | `/documents/{filename}` | Yes | Remove a document and its indexed chunks |
| GET | `/documents/{filename}/file` | Yes | Preview PDF or extracted text with optional `?page=1` |
| POST | `/documents/{filename}/retry` | Yes | Retry a failure or rebuild a ready index |
| GET | `/history?limit=50` | Yes | Read recent questions and answers |
| GET | `/auth/me` | Yes | Read the authenticated user's profile |
| GET | `/analytics`, `/analytics/activity` | Yes | Progress summary and activity history |
| GET | `/health` | No | Process liveness only |
| GET | `/` | No | API welcome response |

## Deployment

- Neither Render blueprint is a complete production configuration. Follow the [deployment guide](docs/DEPLOYMENT_GUIDE.md) before any release. Do not push to main while the release is on hold.
- GitHub Actions checks backend syntax and runs frontend lint, tests, the production build and browser journeys on pushes and pull requests.

- Production needs PostgreSQL, private Supabase Storage, Tesseract for scans and the reviewed pgvector installation after migration 0009. Run a single API worker. See [Document setup](docs/DOCUMENTS.md).
- Set `SECRET_KEY`, `GROQ_API_KEY`, and a restrictive `CORS_ORIGINS` in the host's secret/environment settings.

### Frontend verification

Run these commands in `frontend/` after `npm ci`.

```sh
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
# After preparing the backend virtual environment and model cache
npm run test:release
```

The browser suite uses Edge when installed at the standard Windows path and Chromium otherwise. It starts a local Vite server on port 5183 and intercepts requests to a mock API. The tests check keyboard focus, selected WCAG rules, responsive navigation, sign-in redirects, file actions, citations and quiz grading. Live storage, model responses and database persistence require separate integration checks.

Press Ctrl+K or Cmd+K to search pages and documents. Use Escape to dismiss dialogs and Shift+Enter for a new line in chat. Theme preferences are saved in the browser. [Learning analytics](docs/DATABASE.md#learning-analytics) covers all retained records or a selected UTC date range.

### Supabase PostgreSQL

Set `APP_ENV=production` and supply the Supabase Session Pooler URI through the backend's `DATABASE_URL` secret. Follow [Database setup and migration](docs/DATABASE.md) before starting this version. Alembic manages schema changes explicitly.

PostgreSQL persists accounts, history and metadata for new uploads. New production originals use private Supabase Storage. The candidate stores searchable text and 384-dimensional vectors in PostgreSQL. Keep original files and the legacy Chroma index until restoration and reindexing are verified.

## Project map

- `backend/app/api/`: authentication and RAG/document/history routes
- `backend/app/services/`: text splitting, embeddings, vector storage, retrieval, and LLM calls
- `backend/app/database/`: SQLAlchemy models and database connection
- `frontend/src/`: React routes, auth state, upload, chat, document list, and question history
- `docs/`: sprint notes and technical documentation

Sprint delivery notes: [Sprint 7](docs/Sprint_7.md) and [Sprint 8](docs/Sprint_8.md).

## Known constraints

- Use one API process. Use the ONNX runtime in the candidate image. Legacy Chroma requires its own durable volume.
- The Groq key is backend-only. The offline browser release check substitutes deterministic model output. See [testing instructions](docs/TEST_RESULTS.md) for its scope.

## Isolated release checks

Run the suites sequentially on memory-constrained machines. From backend, use a clean development environment and run `python -m pytest -q` with TEST_DATABASE_URL unset for temporary SQLite. The Windows harness `python ops/postgres_qa.py` needs the embedded PostgreSQL binaries under .venv/pg and creates a disposable local cluster.

The former rag-study-qa project is reserved for v2 production. Never run tests against it. For live integrations with a separate disposable project, keep GROQ_API_KEY, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and SUPABASE_STORAGE_BUCKET in `~/.rag-study-qa.env` outside Git. Use only the isolated private bucket `rag-qa-documents`. Set STUDY_HOSTED_QA=1 for `npm run test:release` from frontend. To exercise native vectors, also set VECTOR_BACKEND=pgvector, EMBEDDING_RUNTIME=onnx and TEST_DATABASE_URL for an empty local rag_test_ database with vector installed. Never use a hosted database for this harness. Password reset email goes to a test outbox.

## License

See [LICENSE](LICENSE).
