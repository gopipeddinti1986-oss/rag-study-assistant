# Implementation Roadmap

This roadmap starts after Phase 1 review. It is a proposal only; no Phase 2 code or schema changes are included in this audit. User approval is required before beginning Phase 2.

## Gate 0 — audit approval and environment truth

1. Review the P0/P1 blockers in [PROJECT_AUDIT.md](PROJECT_AUDIT.md) and choose an accepted order.
2. Verify which database is authoritative for active accounts and identify a non-production PostgreSQL test database. Never use production for destructive migration checks.
3. Confirm storage and retention requirements for PDFs, chunks, chat history and future study artifacts.
4. Keep Groq/API secrets in their providers; confirm no production credentials are introduced into the repo or CI.

**Exit:** approved architecture and isolated test resources identified.

## Phase 2A — backend test foundation and current contracts

1. Define Python version and lock backend dependency graph.
2. Replace print-only scripts with pytest unit/API suites; mock Groq and embeddings; use temp SQLite, temp upload directory and temp Chroma.
3. Add regression coverage for the observed missing-user token case, existing API payloads, user isolation, upload and SSE behavior.
4. Add test-only settings validation that rejects production DSNs and paths.
5. Wire backend tests and frontend lint/tests/build into CI; no deploy in CI test jobs.

**Exit:** existing API contracts have executable, isolated tests.

## Phase 2B — database configuration and migrations

1. Keep `DATABASE_URL` environment-driven; validate PostgreSQL/psycopg URI forms and document a local SQLite development profile plus dedicated PostgreSQL test profile.
2. Add Alembic and create a baseline migration matching existing `users` and `chat_history` schema. Verify actual test schema before any production rollout.
3. Add migration command to the release procedure; remove startup schema mutation only after migration sequencing is validated.
4. Use timezone-aware UTC columns and explicit indexes/constraints in approved revisions; preserve existing data through tested forward migrations.
5. Configure connection pool values by environment and test Supabase pooler behavior, reconnects and bounded timeouts.

**Exit:** clean upgrade/downgrade checks on disposable databases; production migration procedure reviewed.

## Phase 2C — persistence/model architecture

1. Introduce a documented service/repository boundary while preserving current HTTP paths and payloads.
2. Model durable document metadata and chunk ownership references; keep PDF bytes out of PostgreSQL. Select object storage and a vector store before declaring document features durable.
3. Decide whether Q&A history maps to conversation/message entities. Avoid parallel tables that duplicate `chat_history` without a migration/data compatibility plan.
4. Add other requested entities only when a defined feature flow needs them:
   - `conversations`, `messages`: support multi-turn threads.
   - `quizzes`, `quiz_questions`, `quiz_attempts`: quiz generation/answer records.
   - `flashcards`, `study_notes`, `user_progress`: supported study actions and progress.
5. Use UUID primary keys for externally referenced/user-owned entities where appropriate; add FKs, unique constraints, ownership indexes and timezone-aware timestamps.
6. Define deletion/cascade/retention semantics and avoid embedding large PDF bytes in relational rows.

**Exit:** approved ER model, migrations and ownership/isolation tests pass. Do not blindly create all requested tables as unused scaffolding.

## Phase 2D — transaction and error boundaries

1. Move upload/ask orchestration into explicit service functions and keep route handlers focused on HTTP validation/serialization.
2. Define SQL transaction scope and commit/rollback behavior for signup and history.
3. Make document replacement idempotent; stage file/vector changes and implement compensating cleanup where cross-system atomic transactions are impossible.
4. Standardize client error categories while retaining current route paths and compatible response shapes.
5. Separate liveness and readiness and define provider timeouts, safe retry behavior and resource limits.

**Exit:** failure-injection tests show consistent persisted state and useful, stable errors.

## Phase 2E — auth/security and deployment readiness

1. Remove production dependence on default `SECRET_KEY`; define rotation and expiration behavior.
2. Define bcrypt password byte policy and test boundaries.
3. Clear invalid tokens on 401 and route users to sign-in with a concise message.
4. Add rate controls and security headers appropriate to public auth/upload endpoints.
5. Add upload/page/text quotas, model cold-start measurements and safe resource ceilings.
6. Resolve `backend/render.yaml`, root dependency manifest and backend npm manifest duplication after establishing the configured source of truth.
7. Add durable storage, backup/restore and restart tests. Keep credentials outside Vercel client vars and source control.

**Exit:** no P0 blockers remain; manual staging smoke test passes using disposable accounts and documents.

## Candidate Phase 2 data model

```mermaid
erDiagram
  USERS ||--o{ DOCUMENTS : owns
  DOCUMENTS ||--o{ DOCUMENT_CHUNKS : indexes
  USERS ||--o{ CONVERSATIONS : owns
  CONVERSATIONS ||--o{ MESSAGES : contains
  USERS ||--o{ QUIZZES : owns
  QUIZZES ||--o{ QUIZ_QUESTIONS : contains
  USERS ||--o{ QUIZ_ATTEMPTS : makes
  QUIZZES ||--o{ QUIZ_ATTEMPTS : receives
  USERS ||--o{ FLASHCARDS : owns
  USERS ||--o{ STUDY_NOTES : owns
  USERS ||--o{ USER_PROGRESS : tracks
```

This is a discussion outline, not a migration specification. Exact columns, cardinalities, uniqueness, cascade behavior, embedding references, and mapping from existing history require design review first. External object keys and vector IDs should be stored as references/metadata, not PDF bytes in PostgreSQL.

## Migration commands (proposed after Alembic is introduced)

The following commands are a target convention, not runnable in the current repository because Alembic and migration files do not exist yet:

```powershell
cd backend
alembic upgrade head
alembic current
alembic downgrade -1
alembic upgrade head
```

Run upgrade/downgrade commands only with an isolated development/test `DATABASE_URL`. Production rollout should use forward migration after backup and reviewed deployment procedure; do not use production downgrade as a test.

## Approval boundary

The Phase 1 deliverables and their test results are complete. Phase 2 changes database schema, backend behavior, test tooling and deployment procedures. Begin those changes only after the audit blockers, storage decision and migration/test environment are approved.
