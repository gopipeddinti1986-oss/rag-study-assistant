# Phase 10 final audit

**Hold release.** This review covers the local changes on top of 46f88cf and read-only observations of the existing hosted system. No push, deployment, hosted migration, secret change, account creation or production upload was performed.

## Production findings

1. Supabase catalog queries succeeded. Among the expected application tables only users and chat_history were present, both with row security disabled. Metadata reported four SELECT grants across the anon and authenticated roles for these tables. Treat this as a potential exposure. Effective external access and any historical disclosure remain unconfirmed. No account or chat rows were inspected. Review access immediately, including API exposure settings, grants, policies and audit logs.
2. A previous screenshot showed a signing secret. Treat the value as compromised until rotation is confirmed. A limited pattern scan of 170 tracked and non-ignored working files at the time of inspection returned no matching high-confidence credentials. It did not cover Git history, ignored files, hosted values, every credential format or prior screenshots.
3. The hosted schema lacks the Alembic version table and the study tables required by the candidate. Confirm the exact legacy baseline before any stamp. The Render environment key list includes DATABASE_URL, SECRET_KEY, GROQ_API_KEY and CORS_ORIGINS. Values and the backend-to-database connection were not verified.
4. Supabase reported zero private buckets. Render's service variable list lacked SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SMTP_HOST and RESET_ORIGIN. No hosted object or email test was attempted. Groq key presence establishes neither model access nor provider health.
5. Render reports a free service rooted at backend, live commit 46f88cf, automatic deployment from main and no attached disk. The two Render YAML files disagree on CORS and database defaults. The nested file specifies SQLite, which candidate production startup rejects. Neither blueprint provisions all dependencies or runs migrations.
6. The public [Vercel root](https://rag-study-assistant-ten.vercel.app) returned 200 with the earlier frontend title and different assets. Its bundle targets the expected Render hostname. The [health endpoint](https://rag-study-assistant-api-aukx.onrender.com/health) returned 200. OPTIONS for /upload allowed the production origin and returned credentials enabled and a broader method list than the local configuration. A read-only Render log sample contained health traffic. Logging retention, sensitive-data redaction, alerting and recovery are unverified. No Vercel build log or matching release artifact was available.

### Render monitoring follow-up

Render reconfirmed 46f88cf as live. Error-level logs before that release included an unavailable NumPy 2.5.1 pin. A separate query starting 2026-12-27 08:07:21 UTC, immediately after the live deploy, returned no error-level entries at review time. This does not establish request success or absence of errors at other levels.

Three five-minute memory samples from 00:37 to 00:47 UTC on December 28 measured approximately 187–233 MiB against a 512 MiB limit. Two CPU samples were below 0.008 CPU against a 0.15 CPU limit. No HTTP latency series was returned. These sparse observations cover the legacy instance only. Capacity for the candidate's embedding model, OCR and indexing remains unverified.

### Supabase baseline follow-up

Read-only catalog checks confirm that column names, types, nullability, index definitions, email uniqueness and the history-to-user foreign key match the corresponding parts of revision 0001. Both creation timestamps are nullable and timezone-naive. The project has no public Alembic version table or private bucket. This does not authorize stamping. Verify sequence defaults, timestamp interpretation, data integrity, backup restoration and the actual API connection target on an isolated copy first. See [Supabase Data API access controls](https://supabase.com/docs/guides/api/securing-your-api) for the distinction between grants and row policies.

## Local findings

- Fixed a new-account chat crash found by the integrated browser test. The earlier fixture always supplied a conversation. The empty response now includes a message list. Added both an empty-account regression and a full local release journey.
- Authentication uses Argon2id, JWT claims and database-backed invalidation. Owner checks and malformed input handling passed sampled automated tests. Duplicate signup reports account existence. Tokens remain accessible to same-origin scripts. Limits are per process and proxy behavior needs staging verification.
- Document tests exercise validation, ownership, retry, deletion and vector removal. Ingestion runs in the API process with a single worker. Originals, SQL and vectors have separate failure boundaries. Saved quotes and study materials survive source deletion. Confirm retention requirements before launch.
- Retrieval pages through all eligible chunks for lexical scoring. Large-library latency and peak memory remain unknown. Verified excerpts can accompany incorrect model interpretations. Review quality with real provider outputs.
- CI checks backend syntax and frontend tests/build. Backend pytest, hosted integration checks and the full release browser test are outside existing CI. The dependency environment has two conflicts. Many implementation files and migrations are still untracked and absent from deployed HEAD.

See [test evidence](TEST_RESULTS.md), [release gates](PRODUCTION_READINESS.md), [architecture](Architecture.md), [API](API_Documentation.md) and [deployment plan](DEPLOYMENT_GUIDE.md).
