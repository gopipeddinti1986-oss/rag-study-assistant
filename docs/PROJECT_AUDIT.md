# Project Audit

**Scope:** repository at the Phase 1 audit, including all tracked files under `frontend/`, `backend/`, `.github/`, and deployment/documentation configuration. This document records inspection and checks only. It does not alter application behavior or database schema.

## Executive summary

The repository contains a working-shaped React SPA and FastAPI service with signup/login, JWT-protected routes, PDF text extraction, per-user Chroma collections, Groq chat, document listing/deletion/preview, and history. The strongest blockers are verification and operations: the backend has no runnable test environment here, the six files named `test_*.py` are ad-hoc scripts (two call APIs with stale signatures), frontend has no test script or tests, and CI checks only Python syntax plus a frontend build. PostgreSQL support exists, but there is no migration system and only users/chat history are relational. Files and vectors remain local disk state.

The most serious observed application behavior is stale or mismatched login state: an authenticated upload can reach the API and receive `401 User not found.` when the JWT subject has no corresponding row in the database currently serving the request. The client retains tokens in `localStorage` and does not clear or redirect on this response. A prior live browser session in this work thread showed this exact result. This audit did not change or deploy anything.

## Repository inventory and scope

- `frontend/`: Vite/React SPA; route pages, auth context, Axios/fetch API clients, upload/chat panels, dashboard, CSS, Vercel SPA rewrite, package lock and example environment file.
- `backend/`: FastAPI application, auth, SQLAlchemy models/engine, PDF/RAG services, six standalone scripts named as tests, a user-inspection script, Python requirements and a second Render YAML.
- Root: Render Blueprint, unrelated root Python requirements, README and retrospective.
- `.github/workflows/ci.yml`: syntax compilation and frontend build only.
- `docs/`: sprint notes, architecture and API documentation. Existing docs have assumptions that do not always match live implementation and deployment state.

## Feature and route inventory

| Route | Access | Current behavior / audit note |
| --- | --- | --- |
| `GET /` | Public | API welcome response. |
| `GET /health` | Public | Returns static `{"status":"ok"}`; does not verify database, Chroma, model, or Groq readiness. |
| `POST /auth/signup` | Public | Validates name/email/password with Pydantic, hashes password, inserts user, maps duplicate-key `IntegrityError` to 400. |
| `POST /auth/login` | Public | OAuth2 form (`username` carries email), verifies bcrypt hash, returns bearer JWT. |
| `GET /auth/me` | Bearer token | Returns account fields. |
| `POST /upload` | Bearer token | Accepts a PDF up to 25 MiB, extracts page text, chunks, embeds, stores chunks in Chroma and bytes under local upload directory. |
| `POST /ask` | Bearer token | Retrieves five chunks, calls Groq synchronously and saves Q&A. |
| `POST /ask/stream` | Bearer token | Emits SSE sources/tokens/done/error; saves history when generation completes. |
| `GET /documents` | Bearer token | Derives document list and chunk counts from Chroma metadata. |
| `DELETE /documents/{filename}` | Bearer token | Deletes matching chunks, then local PDF. |
| `GET /documents/{filename}/file` | Bearer token | Returns a local PDF for preview. |
| `GET /history` | Bearer token | Returns up to 100 Q&A rows, default 50. |

No durable relational document catalog, conversations/messages, quizzes, flashcards, notes, or progress domain exists. Those are Phase 2 product/database proposals, not existing features.

## Component findings

### Frontend

- React 19, React Router 7, Vite 8, Tailwind 4; JavaScript/JSX without TypeScript.
- Routes are `/`, `/login`, `/signup`, and wildcard redirect. `ProtectedRoute` checks only whether any token string exists; it does not check validity.
- Axios attaches the bearer token from `localStorage`; streaming chat separately uses `fetch` and duplicates token attachment and SSE parsing.
- Dashboard loads documents/history and profile, offers upload/chat, preview, delete, history, and account display.
- No component, API, browser, accessibility, or auth tests. No frontend `test` or `test:*` script.
- `frontend/src/layout/Header.jsx` is unused alongside `frontend/src/components/Header.jsx`; `askQuestion` is unused while `askQuestionStream` is used. These are small duplication/cleanup items.
- The PDF picker validates extension and size client-side, but server-side checks remain authoritative. API errors are displayed in UI; stale-token 401 is not treated as a session-expiration event.
- PDF preview uses an iframe dialog but has no focus trap or Escape handling. Keyboard behavior and responsive/accessibility coverage are untested.

### Backend and route architecture

- `app/main.py` imports routes and runs `Base.metadata.create_all()` at module import. This makes startup depend on a successful database connection and schema creation and provides no versioned migration/rollback path.
- Route handlers directly coordinate SQLAlchemy, filesystem, PDF, embedding, Chroma, and Groq work. There is no repository/service boundary for persistence or shared transaction policy.
- The async upload handler performs synchronous PDF extraction and embedding in the request path. The RAG generation, embedding, and vector calls are blocking work; resource/time limits are not comprehensively defined.
- `ask` and `ask/stream` duplicate retrieval/prompt/source orchestration. The non-streaming LLM import in `routes.py` is unused by current route behavior except the `/ask` endpoint; both routes are separate implementations.
- There is no consistent exception envelope/handler. Streaming failures happen after an HTTP 200 stream begins and are represented as SSE events.
- `GET /health` is liveness only. It does not expose dependency readiness or distinguish database failure.

### Models and persistence

- Existing SQLAlchemy tables: `users` and `chat_history` only.
- `ChatHistory.user_email` references unique `User.email`; a relationship exists. The string email foreign key makes email changes a persistence/ownership concern. No explicit `ondelete` policy is declared.
- Integer primary keys; naive `datetime.utcnow` defaults; no Alembic migrations. User email is unique/indexed; chat history user email is indexed. Question/history pagination has no compound index on `(user_email, created_at)`.
- `create_all` will create missing tables but does not evolve existing tables. Supabase/Render environments can diverge from the checkout without detectable schema revision.
- `DATABASE_URL` is environment-driven. PostgreSQL URLs are rewritten to SQLAlchemy's psycopg dialect; pre-ping and a small pool are configured. SQLite uses `check_same_thread=False`. Pool settings and connection lifetime are fixed in code and not separately tuned by environment.
- Supabase persists users and chat history only. PDF bytes use `UPLOAD_DIR`; embeddings/chunks use persistent local Chroma path. Render free filesystem is ephemeral, so documents/vectors can disappear after restart/redeploy while database users/history remain. This partial persistence can produce empty documents or stale history after a restart.
- `backend/uploads/L01Introduction.pdf` is tracked in the repository despite the root ignore rule for `backend/uploads/`. It should be reviewed for content/ownership and repository hygiene in a later approved phase; this audit did not delete it.

### Authentication and authorization

- Passwords are hashed via Passlib bcrypt. The signup schema permits 8–100 characters while bcrypt implementations commonly have a 72-byte input limit; behavior for longer/multibyte inputs needs a defined policy and tests.
- JWT uses HS256 and an environment secret. Config includes a known development fallback secret, so an unset production `SECRET_KEY` is unsafe. Token is stored in browser localStorage, increasing exposure if an XSS bug is introduced; no refresh/revocation mechanism exists.
- Protected routes look up users by token subject email. If the user row is missing from the active database, the API returns 401 `User not found.`. The frontend neither clears the token nor navigates to login on API 401, causing repeated failures such as upload/history/profile.
- Signup checks for an existing email before insert, then correctly handles an insert race with `IntegrityError`; email case normalization policy is not explicit.
- File and vector access is scoped by authenticated user ID/email. Chroma collection identity is derived from email, so changing an email strands the old collection and does not cascade document ownership.
- No rate limiting, login throttling, lockout, password reset, email verification, CSRF design documentation, or security headers are present. Bearer auth avoids cookie CSRF by default, but XSS/token theft remains relevant.
- `backend/check_user.py` prints every user's password hash. It is not a test and should not be used against production. Hashes are sensitive credential material even though they are not plaintext passwords.

### PDF and RAG pipeline

1. Upload validates basename/`.pdf`, reads at most 25 MiB plus one byte, checks `%PDF-`, and opens bytes with PyMuPDF.
2. Page text is split into 500-character slices independently per page, preserving page number metadata.
3. `all-MiniLM-L6-v2` is lazily loaded via SentenceTransformers and generates vectors.
4. A persistent Chroma collection is selected using SHA-256 of user email; chunks have deterministic IDs from filename hash and index.
5. Retrieval calls Chroma `query_texts`; Groq `llama-3.3-70b-versatile` receives a prompt containing retrieved text and the user's question.
6. Sources are returned/emitted with file and page, and completed answers are stored in SQL history.

Risks/gaps: fixed character splitting can break words/context; OCR is absent for scanned PDFs; large page counts/complex PDFs may consume CPU/memory; no upload request timeout, extraction budget, or per-user quota is defined. The vector replacement sequence deletes old chunks before adding new ones and PDF bytes are written only after embedding/storage, so a failure can leave index/file state out of sync. Chroma and local files are not transactionally coordinated with PostgreSQL. Chroma's local persistence and embedding-function defaults require deployment validation; no vector integration test establishes model compatibility or restart behavior. Question input has no explicit length bound. No prompt-injection/content-trust policy or answer-quality/evaluation suite is present.

### Groq integration

- Uses the Groq Python client, model `llama-3.3-70b-versatile`, low temperature, and `GROQ_API_KEY` from process environment.
- Missing key returns HTTP 503 for `/ask`; in `/ask/stream`, that error is emitted after stream startup as an SSE error.
- Client construction occurs for each invocation. No timeout/retry/backoff, budget/rate control, response-length limit, provider health check, fake provider, or contract tests.
- `test_llm.py` invokes the provider directly and can make a real external request if a key is set. It is not safe as a routine automated unit test.

### Configuration and deployment

- Root `render.yaml` describes a Python web service, Python 3.11.9, generated secret, CORS, local uploads and local Chroma. It intentionally omits `DATABASE_URL` after the prior audit change so a dashboard-managed database secret is retained.
- `backend/render.yaml` is stale and differs: it declares SQLite and only the older Vercel origin. It can mislead or misconfigure a separate Blueprint setup.
- `frontend/vercel.json` rewrites SPA paths to `/index.html`. Frontend API URL is build-time `VITE_API_URL`; local example points to localhost. Production environment is not stored in the repo, appropriately.
- Backend environment example has SQLite default and Supabase URI template; secrets must remain host-managed. The application’s hard-coded secret fallback is a production hazard if configuration is missed.
- Render free service local disk is not durable for uploads/Chroma. Supabase PostgreSQL doesn't fix this. Health checks can pass while Groq is unavailable or local vector state is gone.
- Root `requirements.txt` is unrelated to the backend and pins a large unrelated package set; it includes a different FastAPI/Starlette set and `numpy==2.5.0`. Render uses `backend/requirements.txt`, but the root file is a confusing alternate install path.
- `backend/package.json` and its npm lock contain only axios/react-router-dom and no scripts, while the actual frontend manifest is in `frontend/`. This is stray/duplicated package management.

## Dependency audit

- Backend requirements use broad ranges, not a Python lockfile; identical deploys can resolve different transitive versions. Notable runtime packages include FastAPI, SQLAlchemy, psycopg, ChromaDB, SentenceTransformers, Groq, PyMuPDF, Passlib/bcrypt, python-jose, and python-multipart.
- Frontend direct dependencies use caret ranges with `package-lock.json`; installed lock versions are resolved reproducibly through `npm ci`. The manifest declares Vite 8 and its React/Tailwind plugins.
- Node in this audit environment is 22.22.3; CI requests Node 22. Backend audit environment is Python 3.13.15, whereas Render/CI configure 3.11.9/3.11.
- Python backend packages are absent from this machine, and `pytest` is absent. This prevented import/runtime verification and script execution past first import. Syntax compilation is independent and passed.
- Dependency vulnerability status was not assessed with an advisory scanner; this audit does not claim packages are vulnerability-free.

## Existing checks and exact results

Commands were run from the checkout. No application code or database schema was changed.

| Check | Result | Details |
| --- | --- | --- |
| Backend syntax | **PASS** | `python -m compileall -q backend\app` returned exit 0. |
| Backend import | **FAIL / environment blocker** | Importing `backend.app.main` fails immediately: `ModuleNotFoundError: No module named 'fastapi'`. Other backend runtime requirements are also absent (`sqlalchemy`, `chromadb`, `sentence-transformers`, `groq`, `passlib`, `python-jose`). |
| Existing backend scripts | **6/6 could not run** | `test_chroma.py`, `test_embedding.py`, `test_hashing.py`, `test_jwt.py`, `test_llm.py`, `test_retriever.py` each exit 1 at import because required backend packages are absent. No assertion-based backend suite exists. |
| Backend test discovery | **Unavailable** | `python -m pytest --version` reports no pytest module. Scripts are not pytest tests (no test functions/classes/assertions). |
| Frontend test command | **FAIL / absent** | `npm.cmd test -- --run` returns `Missing script: "test"`. No frontend test files or runner are present. |
| Frontend lint | **PASS** | `npm.cmd run lint` (ESLint) returned exit 0. |
| Frontend production build | **PASS** | `npm.cmd run build` completed with Vite 8.4.6; 94 modules transformed. |
| CI workflow | **Insufficient coverage** | `.github/workflows/ci.yml` compiles Python and builds frontend; it does not install backend requirements, import the application, run backend tests, lint frontend, or run frontend tests. |

The six backend scripts are not equivalent in quality: `test_hashing.py` and `test_jwt.py` print results without assertions; `test_chroma.py` calls `store_chunks(chunks, embeddings)` although the current function also requires filename, pages, and user email; `test_retriever.py` calls `retrieve(query)` although `user_email` is required; `test_embedding.py` may download/load a large model; `test_llm.py` can call a live provider. These are code-inspection findings; package absence prevented reaching their later behavior.

## Prioritized blockers

1. **P0 — restore reliable account/API identity:** observed deployed request returned `User not found.` for a token subject. Reconcile active database with accounts and make client clear/renew invalid identity state after approval.
2. **P0 — persistence correctness:** PDF/vector data are ephemeral and outside PostgreSQL; configure a durable object store and durable vector strategy before relying on uploaded materials.
3. **P1 — backend verification:** install/test against a dedicated test database; add real API/service/model tests. Current scripts cannot be trusted as a passing suite.
4. **P1 — migrations and model evolution:** `create_all` only, no Alembic revision history; any Phase 2 database work needs migrations and tested rollback.
5. **P1 — secrets and authentication hardening:** require production `SECRET_KEY`, decide bcrypt long-password behavior, add rate limits and invalid-token handling, and restrict access to hash-dumping diagnostic script.
6. **P1 — runtime readiness and resource limits:** distinguish DB readiness; bound PDF extraction/LLM runtime and handle synchronous work safely on free compute.
7. **P2 — deployment configuration drift:** stale `backend/render.yaml`, unrelated root requirements, and backend npm package create multiple misleading sources of truth.
8. **P2 — frontend quality gates:** add frontend tests and browser tests for auth/upload/error flows; current lint/build do not verify functionality.
9. **P2 — RAG correctness/quality:** model/vector restart tests, chunking evaluation, OCR decision, prompt-injection safeguards, and citation/answer evaluation are missing.

## Phase gate

Phase 1 deliverables are in the five audit documents. Phase 2 would introduce schema and backend behavior changes, so it is held until the audit blockers and proposed order are approved. No deployment was performed.
