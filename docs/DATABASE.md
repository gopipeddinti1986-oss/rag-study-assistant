# Database guide

Current local head is 0009. It preserves default-deny RLS and removes public and client grants on the public-schema application tables. Review [containment](PRODUCTION_REMEDIATION.md) and [backup procedures](BACKUP_AND_RECOVERY.md) before rollout. The application uses a private owner connection. Do not expose database credentials to clients.

Run commands from backend/ with its virtual environment active. The API no longer creates tables at import. Migrate before starting Uvicorn. The existing Render build and start commands do not migrate automatically.

## Configuration

| Setting | Behavior |
| --- | --- |
| APP_ENV | development defaults to local SQLite. Render defaults to production. Set production explicitly on other hosts. |
| DATABASE_URL | Development may use SQLite or PostgreSQL. Production requires a PostgreSQL URI and a separate strong SECRET_KEY of at least 32 characters. |
| TEST_DATABASE_URL | Used only with APP_ENV=test. The pytest fixtures override the environment, disable dotenv, clear Groq credentials and isolate local file paths. |
| DB_POOL_SIZE / DB_MAX_OVERFLOW | Default 5 persistent and 2 overflow connections per process. Multiply by worker and instance counts when budgeting connections. |
| DB_POOL_TIMEOUT / DB_POOL_RECYCLE | Default checkout wait 15 seconds and recycle interval 300 seconds. Connections use pre-ping and a 10 second connection timeout. |

For Supabase, use the project's PostgreSQL session pooler connection string from Connect. Percent-encode password characters in the URI. Set it in the backend secret store. The driver accepts postgres, postgresql and postgresql+psycopg URI schemes. Production enforces at least sslmode=require. For certificate verification supply sslmode=verify-full and a trusted CA. Use the same database and schema search path for migrations and runtime. Never put this URI in VITE variables.

The API authenticates its own JWTs. It does not forward Supabase Auth identities. Revision 0002 enables PostgreSQL row level security on the ten new tables without direct client policies. Revision 0003 extends it to users and chat_history and adds session version and reset digest and expiry fields. Use the owning backend role for this setup. A separate non-owner role requires an explicit access policy before switching. Owners bypass ordinary RLS, so API queries must still scope by authenticated user. Review existing grants and policies before rollout. Downgrading 0003 removes recovery and session state and deliberately leaves RLS enabled. See [Authentication setup](SECURITY.md).

## Fresh database

Set environment variables first. For development, leave DATABASE_URL unset for the default backend/database/rag.db or point it to a new development database.

```powershell
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m uvicorn app.main:app --reload
```

## Existing installations

1. Identify the authoritative database, take a recoverable backup and rehearse on an isolated copy. Stop writes during migration. Check the active database and the schema search path before proceeding.
2. Run `python -m alembic current`. If a revision exists, upgrade from that revision. If the database is empty, follow the fresh path.
3. For an unversioned installation created by the old API, compare both tables, types, foreign key and indexes against migrations/versions/0001_legacy.py. Check row counts, duplicate emails and orphan history rows. Verify naive timestamps represent UTC. Resolve differences separately. Stamping records a version without creating or validating tables.
4. Only for that verified unversioned legacy schema, run `python -m alembic stamp 0001` once.
5. Run the commands below once per release, before starting the new API. Check row counts, login, history, ownership and uploads on the copy. Review the backup and rollout separately before applying to a live database.

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

Revision 0002 interprets existing naive dates as UTC, fills missing dates with the migration time, makes them required and adds a history ordering index. The original integer account and history IDs remain intact. A schema migration cannot recover accounts from a different database or regenerate missing files.

For a future change, use `python -m alembic revision --autogenerate -m "describe change"` on a migrated development copy. Review generated SQL, especially drops, ownership constraints, custom UTC types and data conversion. Unrelated reflected tables are excluded. The environment runs online migrations.

## Data and ownership

| Tables | Purpose and constraints |
| --- | --- |
| users, chat_history | Unique email and existing email FK preserve the API. Each legacy row is a complete question and answer. History must be addressed before deleting a referenced user. |
| documents, document_chunks | One filename per owner, unique object key, positive page counts, ordered chunk references with one-based page numbers. No PDF bytes in SQL. |
| conversations, messages | Separate ordered threads with a unique position per conversation and constrained sender roles. Single-turn endpoints continue writing only chat_history. |
| quizzes, quiz_questions, quiz_attempts | Ordered questions, answer keys and attempts with positive totals and bounded scores. |
| flashcards, study_notes, user_progress | Per-user cards, notes and one progress value from 0 to 100 per topic. |

New rows use UUID keys and UTC creation times. Indexed user IDs reference users. Composite owner and parent foreign keys prevent attaching a child to another account's parent. Deleting a parent cascades to its children. The repository binds reads and mutations to a persisted user. Services control commits and rollbacks. Database errors return a detail string with 409 or 503. Existing signup conflict and stream event contracts remain in place.

Revision 0007 adds structured settings, evidence and response snapshots to existing learning tables and adds a deck index and review scheduling fields to flashcards. See [Learning tools](LEARNING_TOOLS.md).

Revision 0006 extends conversations with a pinned document UUID, revision, activity timestamp and history boundary. Messages store citation snapshots in JSON. The document UUID survives document deletion so the API can require an explicit scope change. See [study conversations](CONVERSATIONS.md).

Revision 0005 records the embedding model identifier on documents. Reindex older rows after migrating. See [retrieval setup](RAG.md).

Revision 0004 adds per-owner checksum uniqueness, storage type, status, attempts and sanitized errors. Page count is unknown until processing completes. The SQL catalog drives the library, and retrieval filters on ready filenames. Earlier catalog rows retain their local storage keys. See [document operations](DOCUMENTS.md) for migration limits, recovery and consistency across storage systems.

## Isolated test run

Install requirements-test.txt in a dedicated development environment. Run from backend/. The default uses a fresh temporary SQLite file. For PostgreSQL supply a new, empty, disposable database on a local server. The test role must be able to create and drop its own tables. Use local credential configuration. Do not use a tunnel to any shared or production database.

```powershell
python -m pip install -r requirements-test.txt
python -m pytest tests -q
$env:TEST_DATABASE_URL = "postgresql://localhost/rag_test_phase2"
python -m pytest tests -q
```

Use a fresh database for each PostgreSQL run. The fixture rejects pre-existing tables. The migration test downgrades to base, loads a legacy fixture, and verifies upgrade, downgrade and re-upgrade. For manual rollback rehearsal on a separate disposable migrated copy only, set APP_ENV=development and DATABASE_URL to that copy.

```powershell
python -m alembic downgrade 0001
python -m alembic upgrade head
```

Downgrading to 0001 drops all ten new tables. Downgrading to base also drops accounts and history. Restore from backup for a data-preserving recovery.

The Phase 2 suite passed on temporary SQLite and local PostgreSQL 17. It uses real PDF extraction and simulated embedding, vector storage, retrieval and generation. It does not exercise a hosted Supabase project, Chroma persistence or live Groq. The older top-level smoke scripts are excluded from default pytest discovery because they execute on import and may call external providers.

## Learning analytics

Revision `0008` adds dated flashcard reviews, a flag for imported questions and indexes for owner and time. From `backend/`, run `python -m alembic upgrade head` against the intended database before starting the updated API. Back up first. Downgrading to `0007` discards review events and import flags. Existing lifetime counters remain.

The authenticated routes `GET /analytics` and `GET /analytics/activity` accept optional inclusive `start` and `end` UTC dates in YYYY-MM-DD format. The activity feed uses `offset` and `limit` (default 10, maximum 50) and returns `next_offset`. Later requests see newly committed changes, so refresh from the first page if records change while paging.

- Counts reflect retained uploads and conversations by creation date. Questions include saved user messages and legacy questions. Copies created by continuing an earlier question are excluded from revision 0008 onward. Older copies have no reliable provenance and may count twice.
- Completed quizzes count distinct quizzes attempted in the period. Average score gives every attempt equal weight. Accuracy divides all correct answers by all answers. Both include retakes and self-assessed questions. Missing percentages are null.
- Topic accuracy combines quizzes by trimmed, case-insensitive topic with the quiz title as fallback. Up to five topics below 60% and five at or above 80% are highlighted. Counts show the sample size. This is quiz performance, not a mastery assessment.
- All-time flashcard results use lifetime counters. New reviews are recorded in the same transaction as scheduling. Date filters and activity include only timestamped events. The due count and collection size always describe the current collection.
