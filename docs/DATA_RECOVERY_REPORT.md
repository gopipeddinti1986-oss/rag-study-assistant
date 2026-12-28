# Data preservation report · 11A.2

**Blocked on 2026-12-28 UTC.** No production backup was created, exported or verified. No recovery point is established. Existing provider backups are unknown. No files were staged in the repository.

## Inventory

| Asset | Evidence and location | Preservation status |
| --- | --- | --- |
| Active accounts and history | QA lookup succeeded. SQL destination unknown. Possible default backend/database/rag.db with -wal, -shm or -journal siblings | File presence, counts, size and integrity unknown |
| Expected Supabase | public.users has one row and public.chat_history has zero | Aggregate inspection only. No verified backup |
| Uploaded files | Deployed default backend/uploads under a user ID directory. UPLOAD_DIR may override it. File write follows vector indexing | No complete file inventory or checksums |
| Chroma and document metadata | PersistentClient defaults to backend/database/chroma with email-derived collection names. CHROMA_DIR may override it | No verified collection counts, metadata or index state |
| Other runtime artifacts | Temporary processing files, caches and other generated state | No filesystem visibility |

The [Render free plan](https://render.com/docs/free) lacks shell and SSH access. Local writes can disappear at spin-down, restart or redeployment. No persistent disk or authorized live file export was available. GET /documents may create a collection, so it was excluded. QA access cannot establish other owners' inventories. A local file or synthetic fixture cannot establish production provenance. No conclusion about permanent loss is possible.

## Preservation gates

1. Urgently determine whether Render can provide a non-disruptive consistent capture of the existing instance. Request authorization before external support contact or a new backup destination. Do not change plans, restart or assume the instance will remain alive.
2. If safe access becomes available, use the [backup runbook](BACKUP_AND_RECOVERY.md). Preserve the source and intended target separately. Require encryption, restricted access and evidence of a consistent recovery point across all stores. If consistency needs a write freeze, obtain separate approval first.
3. Keep a protected manifest with opaque asset IDs, capture time, version, byte counts and SHA-256 digests. Verify encrypted archives and restored content separately. Exclude secrets, personal filenames and raw content from reports.

## Isolated verification

| Check | Result |
| --- | --- |
| SQLite integrity and foreign key checks or PostgreSQL restore | Blocked without source backup |
| User and history counts, owner references | No restored data to compare |
| Document metadata and uploaded byte checksums | No captured manifest |
| Chroma collections, chunk IDs, dimensions and document linkage | No consistent snapshot |
| Latest migration chain on an isolated clone | Not run on production data |

Prior fixture rehearsals do not satisfy these checks. Follow the [migration plan](DATABASE_MIGRATION_PLAN.md) only after preservation and a separate decision.
