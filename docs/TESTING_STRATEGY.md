# Testing Strategy

## Current status

See [PROJECT_AUDIT.md](PROJECT_AUDIT.md) for the exact audit run. In this environment, backend source compilation passed; backend imports and six existing scripts could not run because Python requirements are not installed. `pytest` is not installed. Frontend lint and production build passed. Frontend test command failed because the package has no `test` script.

The files `backend/test_*.py` are scripts with top-level execution and print statements, not an automated test suite. Two calls do not match current function signatures. The current CI does not execute any behavioral tests. Do not count the frontend build or Python compilation as passing functional tests.

## Safety rules

- Unit tests must not contact Supabase, Groq, Vercel or Render.
- Use a disposable SQLite database and temporary Chroma directory for fast tests. Never point test settings at a production `DATABASE_URL`, `UPLOAD_DIR`, or `CHROMA_DIR`.
- PostgreSQL integration tests must use a dedicated test database/project/schema and an explicit opt-in test DSN. Confirm test identity in setup; fail closed if the DSN resembles production.
- Migration tests must run against disposable databases only. Test upgrades and downgrades from a known prior revision. Never run downgrade/cleanup against the Supabase production project.
- Mock Groq and SentenceTransformer for routine CI. Keep a separate manual/opt-in smoke test for provider credentials and model downloads; make spend/network implications explicit.
- Use `tmp_path`/temporary directories for uploaded PDFs, generated vectors, and SQLite files. Clean them after each test.
- Tests must assert outcomes and status/body contracts; printed output alone is not a test.

## Backend test layers

### 1. Pure unit tests

- Text splitting: empty input, short input, exact boundary, boundary + 1, multibyte text, no unexpected empty chunks.
- PDF processing: valid text PDF, invalid signature, malformed PDF, no text/scanned PDF behavior, upload size boundary, filename sanitization, extraction exceptions.
- Embeddings: cache/model factory called once, vector count/dimensions, empty input policy; fake encoder in default suite.
- Vector adapter: user collection isolation, stable IDs, replacement of shorter file, list counts, query sources/page metadata, deletion, missing/empty collection behavior.
- Password hashing: verify correct/wrong password, hash not equal to plaintext, policy boundaries including multibyte passwords.
- JWT: valid token, expiry, malformed/signature mismatch, missing subject, missing user.
- Groq adapter: no-key response, provider exceptions, empty response, stream token sequence, timeout; mocked SDK.

### 2. Model/repository tests

- User/chat relationships and ownership; verify unique email, required fields, indexes and FK behavior.
- CRUD and `created_at` timezone semantics.
- Transaction commit/rollback on repository failures.
- Duplicate-signup race/constraint behavior.
- UUID and FK constraints after Phase 2 design approval.

### 3. API integration tests

Use FastAPI `TestClient`/HTTPX with dependency overrides and isolated DB/storage/vector adapters.

- Signup validation, duplicate signup, login success/failure, `/auth/me`.
- Missing/invalid/expired token and current-user-missing cases; expected 401 and frontend-facing response.
- Upload PDF validation, success and stored artifact metadata; ensure user A cannot read/delete/query user B's document.
- Ask with no docs, answer success, source metadata, history persistence, provider failure.
- SSE event order and error semantics; client parser with fragmented/multiple events.
- Document list, preview and deletion; path traversal attempts and filename edge cases.
- History owner filter, limit clamping and ordering.
- CORS preflight for configured Vercel origin and rejection of unknown origin.

### 4. PostgreSQL and migrations

- Run integration checks against dedicated temporary PostgreSQL (container/CI service or isolated test project) using the same SQLAlchemy dialect/driver as production.
- Upgrade from empty DB through all revisions; verify schema and seed-free startup.
- Upgrade from prior schema fixture; verify preserved data and constraints.
- Downgrade one/all revisions and re-upgrade. Use disposable database snapshots, never production.
- Test pool checkout, reconnect/pre-ping behavior, connection failure and bounded timeout.
- Include ownership queries, concurrent signup constraint and transaction rollback.
- Verify UTC-aware timestamps and query indexes with PostgreSQL catalog inspection.

### 5. Frontend component/API/browser tests

- Add a maintained React test runner and DOM testing library after choosing supported versions; current package has no test runner.
- Login/signup: accessible labels, required validation, loading, duplicate/email errors, network errors, token persist, invalid-token cleanup and redirect.
- Upload: file type/size, drag/drop, progress, success, API validation errors, network failure and retry.
- Chat: disabled/loading state, SSE events, JSON error, no documents, Groq-not-configured error, citations and preview callback.
- Dashboard: list/history/profile loading and failures, delete confirmation, refresh, preview open/close, stale-token response.
- Browser E2E in a local deployment with isolated backend: create account, upload fixture PDF, ask mocked question, inspect source, delete. Do not use production account or document.
- Keyboard checks: focus order, visible focus, dialog Escape/focus restoration, screen-reader status/error announcements, narrow viewport.

## CI gates

Suggested required PR checks after suite creation:

1. Python 3.11 environment from locked backend dependencies.
2. Ruff (or chosen formatter/linter) and Python compile/import check.
3. Backend unit and API integration tests using disposable SQLite, with no secrets.
4. Migration tests on disposable PostgreSQL service.
5. `npm ci`, frontend lint, component tests and Vite production build.
6. Optional browser E2E job with mocked Groq and temporary storage.
7. Dependency/advisory scan as a separate reviewed gate.

CI must not deploy from test jobs or receive production secrets.

## Current commands and known result

```powershell
# Current backend syntax check (passed in audit environment)
python -m compileall -q backend\app

# Current backend discovery is unavailable: pytest is not installed
python -m pytest

# Current frontend quality checks (both passed)
cd frontend
npm.cmd run lint
npm.cmd run build

# Current frontend tests are unavailable: no test script is declared
npm.cmd test
```

The six existing backend scripts are not safe CI tests: `test_llm.py` can call Groq; `test_embedding.py` can load/download model artifacts; Chroma/retriever scripts contain outdated function calls; hashing/JWT scripts print instead of asserting. Convert them into isolated test cases before treating them as coverage.
