# Phase 11 production remediation

## 11A.1 and 11A.2 incident hold

[Investigation](PRODUCTION_DATABASE_INVESTIGATION.md) confirms frontend routing and a QA identity mismatch. [Preservation](DATA_RECOVERY_REPORT.md) is blocked by unavailable runtime access. No production changes were made.

Immediately seek redacted running connection metadata and determine whether a provider-assisted capture is possible without disruption. In parallel seek separate approval for [legacy ACL containment](SECURITY.md) after the dependency check. Defer secret rotation and any restart until state is protected and separately authorized. The [migration design](DATABASE_MIGRATION_PLAN.md) is pending review.

## Phase 11A pre-change checkpoint

The approved containment run paused before privilege or environment changes. See [security snapshot](SECURITY.md) and [verification](TEST_RESULTS.md). A dedicated production QA account was created and retained. The supplied Supabase project did not reflect that signup. Do not infer the live database from the project name alone.

Recovery plan prepared before mutation. Preserve the current deployment, configuration metadata, data and local originals. If a containment transaction fails, roll back the entire transaction. If the API loses access after commit, restore only the confirmed private backend role's minimum schema, table and sequence rights and applicable role-specific policies in a reviewed transaction. Preserve client denial and RLS. Do not replay the broad historical ACLs. If rotation fails, keep the same application build and recover with a fresh secret. Never restore the exposed key. Verify health, QA login, token invalidation and aggregate record preservation before reopening traffic.

**NO-GO. Local work only.** No hosted record was read from the application tables. No hosted data, permissions, secrets, buckets, releases, billing settings or branches were changed. The existing production app remains on its earlier release.

## Urgent incident plan for separate approval

Read-only PostgreSQL metadata showed that both anon and authenticated have public schema usage and effective SELECT, INSERT, UPDATE, DELETE and TRUNCATE privileges on both legacy tables. Neither role bypasses RLS, but both tables have RLS disabled and zero policies. Therefore the database permissions allow unauthorized access under these roles. The Data API schema setting was unavailable in the inspected SQL settings. Internet reachability, available HTTP operations and prior disclosure have not been established. No private rows or external access attempts were needed. See [Supabase Data API guidance](https://supabase.com/docs/guides/api/securing-your-api).

1. **Containment approval** — preserve access logs and permissions, confirm the actual API database principal owns the tables, verify no direct-client dependency and establish an emergency access path. Review Data API exposed schemas, GraphQL, views and privileged functions. If the backend relies on another principal, grant only the reviewed private role the necessary rights and policies before containment. Do not grant access to general client roles.
2. Review backend/ops/contain_legacy.sql on the verified target. After approval run as owner in a monitored window. It enables default-deny RLS and revokes public and client table and owned sequence privileges atomically. The application authenticates FastAPI JWTs, not Supabase Auth IDs. No client SELECT policy is appropriate. Do not force RLS on the application owner with this design. Recheck policies, effective table, column and sequence privileges and API health. If containment fails, keep public exposure closed and repair backend access separately.
3. **Incident response approval** — investigate historical reads and writes, including potential password hash exposure and unauthorized account changes. Preserve evidence, determine affected users, assess notification and password reset needs. Rotate the signing secret under the [rotation plan](SECRET_ROTATION.md). Changing secrets can restart Render. Reserve a recovery window and capture any ephemeral originals first.
4. **Release approval** — separate from containment. Rehearse [backup and recovery](BACKUP_AND_RECOVERY.md), then follow the [deployment sequence](DEPLOYMENT_GUIDE.md). Do not rely on the release migration as immediate incident containment.

## Local implementation

| Area | Changed paths relative to the repository |
| --- | --- |
| Secret checks and startup | backend/.env.example, backend/app/config.py, backend/app/main.py, backend/app/services/preflight.py |
| Object access | backend/app/services/storage.py, backend/app/services/processing.py, backend/app/api/documents.py, backend/ops/bucket.json |
| Privileges and recovery | backend/migrations/versions/0009_private_tables.py, backend/ops/contain_legacy.sql, backend/ops/postgres_qa.py, backend/tests/test_database.py |
| QA and scans | backend/tests/test_remediation.py, backend/tests/conftest.py, backend/tests/release_server.py, backend/ops/history_scan.py, backend/ops/legacy_inventory.py, backend/requirements-test.txt |
| Runtime and vector proof | .gitignore, backend/.dockerignore, backend/Dockerfile.staging, backend/evaluation/compare.py and backend/evaluation/pgvector/ |
| Runbooks | This report, VECTOR_STORAGE_COMPARISON, BACKUP_AND_RECOVERY, SECRET_ROTATION, PRODUCTION_READINESS, DEPLOYMENT_GUIDE, TEST_RESULTS and related architecture, database, retrieval and security references |

The PostgreSQL migration targets the public schema. It revokes direct clients on 13 app tables plus migration metadata and on the two legacy ID sequences. Ordinary RLS defaults to denial for non-owners without policies. Owner sessions bypass ordinary RLS, so cross-user protection depends on API filtering. The dedicated non-superuser owner test is intentional. Additional environments must review inherited grants, policies, role membership and schema search paths independently.

Storage configuration is a proposed private bucket payload only. Production uploads require private service credentials and a standard project URL. HTTP redirects and inherited proxies are disabled for the storage client. Catalog lookup and file materialization verify the numeric owner prefix. Never expose the service key to React. Review storage.objects policies for broad grants even if the bucket is private. The service role can bypass RLS. Test two synthetic accounts and compare authorized downloads before release.

## Capacity, hosting and external dependencies

- Supabase metadata showed an 11 MB database, a server ceiling of 60 connections, no buckets and vector extension 0.8.2 available but uninstalled. The default five pooled plus two overflow connections assume a single API process. The server ceiling is shared and does not prove seven slots are available. Verify pooler and storage quotas separately.
- Render currently uses free compute with 512 MiB and 0.15 CPU, no persistent disk and auto-deploy enabled. Model initialization alone took 22.41 s in a local comparison process with 432.9 MiB resident after load. The Python process peaked at 507.4 MiB during comparison. This excludes the Node child and is not a Render load test. Budget additional headroom for HTTP, Chroma, OCR, Argon2 and simultaneous requests. Benchmark under target limits before purchasing capacity.
- A [Render disk](https://render.com/docs/disks) requires paid compute. [Free Render web services](https://render.com/docs/free) block standard outbound SMTP including port 465. Evaluate paid hosting or a separately approved HTTPS email integration. Native pgvector may save a disk but consumes database storage and compute. Groq, email, backup retention and extra staging environments may incur costs. No purchase or upgrade was made.
- The single-worker queue reclaims processing jobs and flags interrupted deletes. It has no distributed lease. Avoid overlapping workers, recover interrupted object writes and reconcile incomplete vector sets. Test a real redeploy with pending work on staging.
- Prefer the [pgvector staging trial](VECTOR_STORAGE_COMPARISON.md) before committing to a new vector store. Keep Chroma in the application until migration, rollback and quality gates are approved.
- The hosted project is not a sandbox. No separate authorized staging project, provider credentials or SMTP mailbox were available. No production Groq key was retrieved. See [test evidence](TEST_RESULTS.md) for local coverage.
