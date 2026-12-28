# Deployment and recovery guide

**Planning only. Release is on hold.** Do not push to main, edit production settings, run hosted migrations or deploy without explicit approval. Render currently follows main. Check the [gates](PRODUCTION_READINESS.md) first.

## Separate v2 release

Use only release-v2 and the new rag-study-assistant-v2 projects. Leave main, the legacy Blueprint, hosting and support request unchanged. Git-triggered Vercel builds from this branch are disabled at both possible project roots. Deploy explicitly to the independent Vercel project after verifying its project ID and API origin. Use a new Render service with automatic deployment off. Set both CORS_ORIGINS and RESET_ORIGIN to the new frontend HTTPS origin. Generate an independent signing key. Never copy a legacy token or QA credential to production.

Use only the owner-designated empty Supabase project fzmavtszodjkficblxwo for v2. Retire its QA credentials and exclude it from all test harnesses. Confirm no application data, back up the original schema and storage inventory and verify recovery before changes. Run the empty-database steps below, create a private bucket and confirm no public or client access. Check API readiness and storage before routing the new frontend. Test isolated registration, login, upload, retrieval, deletion, two-account isolation and persistence across a restart of v2 only. Do not expose a partial deployment. Legacy recovery is separate from launching an empty v2.

## Future legacy import

Keep the original snapshot immutable and encrypted. Verify SQLite integrity including WAL, inventory uploads and Chroma, and hash originals. Take a consistent backup of v2 and restore it to a private disposable clone. Run the rollback-only rehearsal below. Review conflicting identities with the owner without merging by email alone. Verify password compatibility, unique IDs and every ownership mapping. Reconcile users, history, documents and learning records by source ID, count and checksum. Preserve page and slide metadata. Copy verified files to unused private keys and reindex under the matching v2 owner and model. Test login, history, previews, citations and cross-account denial on the clone. Pause v2 writes for a final backup and reconciled import only after approval. Switch to the validated copy, preserve the previous v2 target for rollback and retain the legacy deployment. Never run the rehearsal helper as a production import.

The legacy recovery and cutover instructions below apply to recovered data only. They do not authorize modifying the old deployment.

## Environment inventory

Use [the backend template](../backend/.env.example) locally. Keep secrets in backend environment settings. Never expose credentials through VITE variables, screenshots, command output or Git.

| Scope | Settings and checks |
| --- | --- |
| Vercel | Project root frontend, npm ci, npm run build, output dist, SPA rewrite from frontend/vercel.json. Set VITE_API_URL to the HTTPS API origin without trailing slash before building. Missing configuration falls back to loopback. |
| Render | Use backend/Dockerfile.staging with backend as context. The image sets APP_ENV=production, installs requirements-runtime.txt and English Tesseract, caches MiniLM and starts one Uvicorn worker without access logging. Verify the actual image before promotion. |
| Database | DATABASE_URL must be a PostgreSQL session-pooler URI with encoded credentials and TLS. Verify certificate settings, principal and search path. Size DB_POOL_SIZE, DB_MAX_OVERFLOW, DB_POOL_TIMEOUT and DB_POOL_RECYCLE against the pooler budget. TEST_DATABASE_URL belongs only in isolated tests. |
| Identity | Rotate SECRET_KEY to a fresh high-entropy backend secret, at least 32 characters. ACCESS_TOKEN_EXPIRE_MINUTES accepts 1–60. Set CORS_ORIGINS to comma-separated exact trusted HTTPS origins without paths or trailing slashes. |
| Recovery | Match RESET_ORIGIN to the trusted frontend. Use RESEND_API_KEY and verified SMTP_FROM over HTTPS on Render. Elsewhere implicit TLS SMTP requires SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM. Verify inbox delivery, expiry and one-time use. |
| Documents | DOCUMENT_STORAGE=supabase, SUPABASE_URL, private SUPABASE_STORAGE_BUCKET (default study-documents) and backend-only SUPABASE_SERVICE_ROLE_KEY. Allow the supported MIME types and size limit. UPLOAD_DIR is for local originals. Ensure writable temporary space. OCR_LANGUAGE defaults to eng. |
| Retrieval | Use VECTOR_BACKEND=pgvector, EMBEDDING_RUNTIME=onnx and EMBEDDING_BATCH_SIZE=4. Pin EMBEDDING_MODEL and EMBEDDING_REVISION, pre-cache the model, verify EMBEDDING_BATCH_SIZE, CHUNK_TOKENS and CHUNK_OVERLAP. Changing model identity requires reindexing. Test RAG_TOP_K, RAG_MIN_SIMILARITY, RAG_RERANK and RAG_CONTEXT_BYTES against the evaluation set. |
| Generation | Configure GROQ_API_KEY and GROQ_MODEL=openai/gpt-oss-20b for server-side use. Test streaming and structured responses with synthetic material. Never use an xAI credential for Groq. |

## Before any rollout

Keep the existing Render instance untouched pending recovery. Its active database is SQLite. A Supabase dump alone cannot protect those accounts. Request a consistent SQLite snapshot including WAL, uploads and Chroma through the existing support thread. Verify encryption, hashes, timestamps and retention. Restore a copy with its sidecars offline and run SQLite integrity and foreign key checks. Back up the separate Supabase destination including grants and verify a restore independently. Follow [the backup checklist](BACKUP_AND_RECOVERY.md).

Use the rollback-only helper in `backend/ops/legacy_rehearsal.py` against an isolated local rag_test_ PostgreSQL clone. Reconcile normalized email conflicts manually, retain ID maps privately and verify counts, password compatibility and chat ownership. This helper covers users and legacy chat only. Inventory every additional table and file separately. Stop for missing data or unresolved differences.

Build `docker build -f backend/Dockerfile.staging -t study-qa backend` on a Docker host. Both candidate blueprints disable automatic deployment locally. They have no effect on the current service until applied. Validate runtime compatibility, memory, OCR and HTTPS mail in staging.

1. Once recovery is verified, check legacy RLS and client grants. Follow [rotation instructions](SECRET_ROTATION.md) during cutover. Reject old tokens and test fresh login. Never restore the compromised secret.
2. Review the complete diff including new files. Verify blueprint parity and record the exact release SHA. Arrange a controlled deployment window and prevent automatic promotion. Use separate staging credentials, storage and a disposable database.
3. Verify a clean target build. Run the [test procedure](TEST_RESULTS.md). Confirm model loading and OCR under target memory and CPU limits. Check large inputs and simultaneous requests.
4. Back up PostgreSQL, private originals and necessary legacy files, and record the Chroma model revision and index snapshot. Verify encrypted backup access and retention. Restore to an isolated target. Check counts, relationships and representative document checksums. Document actual recovery time and acceptable data loss.
5. Rehearse [the legacy migration procedure](DATABASE.md#existing-installations) on that copy. Compare both tables, indexes, constraints and timestamp semantics to 0001. Never blindly stamp. Only after an exact unversioned match does the baseline procedure apply. An empty database instead starts from the first migration. A previously versioned database continues from its recorded revision.

From backend in the intended isolated environment, after baseline verification and preparation, run the following.

```sh
python -m alembic current
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

Require revision 0009 for this candidate. Only after confirming an unversioned 0001 match on a restored copy, run `python -m alembic stamp 0001` before upgrading. Never stamp a fresh or mismatched schema. Revision 0009 targets public and assumes owner access. Verify owner access, RLS and client-role restrictions. Provision the reviewed private bucket using backend/ops/bucket.json in the approved environment. Alembic does not import old local files. Reconcile catalog entries and originals, then rebuild missing vectors from those originals.

After 0009, verify that the vector extension is installed in public or extensions and visible to the backend role. For a new staging target with an existing extensions schema, use `CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions`. As the trusted table owner, run `psql -X -v ON_ERROR_STOP=1 -f ops/pgvector.sql` once from backend using private connection settings. This separate transaction creates public.study_vectors. Verify RLS, client denial, owner access and cascading deletion. Reindex with the pinned embedding runtime, compare ownership, chunk IDs, metadata and citations against the retained index, and check results after a controlled staging restart.

## Release sequence after recovery and verification

- Freeze writes and take a final consistent backup. Apply the rehearsed migration once against the confirmed target. Stop if any verification differs.
- Start the API with `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log` on Render. Confirm liveness and independently test SQL, storage, indexing and generation. Record the deployed SHA and sanitized startup logs.
- Build the matching frontend with its production origin. Verify Vercel build logs and direct routes such as /documents and /analytics. Check allowed and disallowed CORS origins, authenticated calls and end-to-end streaming.
- Use authorized synthetic accounts to repeat all 15 [browser checks](TEST_RESULTS.md). Verify restart persistence, cross-account denial, password recovery and deletion. Inspect logs for request failures without retaining tokens, file contents or personal data. Monitor API errors, memory, queue age, disk usage, database connections and provider timeouts.
- Reopen writes only after checks pass and the operator accepts the release.

## Abort and recovery

On schema mismatch, missing data, failed isolation, unavailable indexing or elevated failures, stop promotion and keep writes paused. Preserve diagnostics and a copy of new data. Restore the prior compatible frontend and backend as a pair. If schema compatibility is uncertain, restore the verified database and originals to an isolated replacement, then validate before switching. Rebuild Chroma with the recorded model if necessary. Avoid destructive downgrade commands as a recovery shortcut. Recheck accounts, counts, authorization, sample citations and recovery controls before resuming traffic.
