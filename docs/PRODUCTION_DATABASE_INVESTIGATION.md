# Production database investigation · 11A.1

## Decision on 2026-12-28 UTC

**NO-GO.** The API can resolve a dedicated account missing from the intended database. The live engine, destination, database role, schema and root cause remain unconfirmed. No new registration, configuration change, permission change, restart or deployment was performed.

## Production route and source

- The Vercel production alias rag-study-assistant-ten.vercel.app reported READY. Its served bundle /assets/index-D0SF1yEC.js referenced rag-study-assistant-api-aukx.onrender.com. The React client uses VITE_API_URL at build time. The Vercel rewrite serves the SPA. The observed bundle points to the expected backend.
- Both platforms reported commit `46f88cf3a358241354cdfcbe1003cfd25c435518` from gopipeddinti1986-oss/rag-study-assistant. Render service rag-study-assistant-api-aukx (`srv-dcoa25cipgvc73eq2o90`) runs main, directory backend, build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Deployment dep-dcocbhqvcj2c7382icng went live December 27 at 08:07:20 UTC on one free instance without a disk.
- Render lists CHROMA_DIR, CORS_ORIGINS, DATABASE_URL, GROQ_API_KEY, PYTHON_VERSION, SECRET_KEY and UPLOAD_DIR. Only names were available. [Saved settings](https://render.com/docs/configure-environment-variables) alone cannot establish running values. No Render PostgreSQL instance was listed in this workspace. External PostgreSQL remains possible.
- Of 95 startup-window log entries on December 27 from 08:04 to 08:09 UTC, startup completed with no identifiable database provider or destination. Two server failure events at 08:12:50 and 08:27:59 were followed by availability events about 30 seconds later. Neither cause nor data loss follows from those events. Three matching POST /upload app log entries since 08:04 had statuses 401, 422 and 401. These entries cannot establish the complete upload inventory.

## How the deployed API resolves identity

At the deployed revision, backend/app/config.py loads dotenv and reads DATABASE_URL. When absent, it defaults to SQLite at backend/database/rag.db. An explicit SQLite setting is possible. PostgreSQL URLs are normalized for psycopg. A failed PostgreSQL connection does not trigger automatic SQLite failover. Startup uses create_all. SQLAlchemy uses one session factory for signup, login, profile and history. Unqualified users and chat_history depend on the live connection's search path.

The HS256 token carries an email subject. GET /auth/me loads a user through that session. Document endpoints use the same authentication dependency but local files and persistent Chroma supply document content and metadata. There is no separate deployed SQL document store. See [storage evidence](DATA_RECOVERY_REPORT.md).

The local working tree goes beyond the deployed commit with production PostgreSQL enforcement, Alembic through 0009, session versions, owner-scoped document tables and private storage support. Local tests and configuration do not describe the running instance.

## Marker and destination evidence

1. Reused the protected QA token for GET /auth/me. The response matched the dedicated QA identity. Only match results were retained in the report. This establishes a live lookup, without independently retesting password login.
2. On the expected Supabase project eouiezafyxwygghyvszi, eu-west-1, the SQL inspection session reached the primary postgres database with public and extensions in its search path. An exact QA email existence check against public.users returned false. Aggregate counts remained one user and zero chat history rows.
3. Only public and auth had users relations in the inspected catalog. No other application database was evident. No public documents, document_chunks or alembic_version tables were found. No concurrent psycopg or separate postgres owner connection was identified in the sampled activity. Idle connections, pooling and sampling make this inconclusive.
4. The evidence contradicts the two paths seeing the same public.users state. It does not distinguish a local database from another PostgreSQL target, differing role or namespace, or a configuration discrepancy. The inspector's search path is not the API's search path.

## Evidence needed next

Obtain a redacted description of the effective running database from the owner or an existing provider diagnostic. Record only engine, project identifier, database, effective role, schema and search path. Compare against the deployment's saved configuration without copying values. For SQLite confirm the resolved main file and sidecars. Repeat the same marker existence check at the verified source and immediately follow the [preservation gates](DATA_RECOVERY_REPORT.md). Do not add a diagnostic route or trigger a rollout to collect this evidence.
