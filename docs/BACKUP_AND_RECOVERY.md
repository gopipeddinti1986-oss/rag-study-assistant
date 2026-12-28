# Backup and recovery runbook

## 11A.2 preservation hold

[Live recovery status](DATA_RECOVERY_REPORT.md) takes precedence over all procedures below. No production write freeze, restart, export to a new destination or restore is authorized by this runbook.

If non-disruptive access and an approved encrypted destination become available, inventory resolved paths, sizes and sidecars without reading unrelated content. Use the SQLite online backup API from a read-only source connection to a new encrypted-volume destination. Include committed WAL state through the API. Never copy only the live main file, force a checkpoint or remove sidecars. On the isolated copy require integrity_check to return ok, foreign_key_check to return no violations and snapshot totals to reconcile.

For Chroma require a version-compatible consistent export or provider-coordinated application-consistent snapshot of metadata and index segments together. Do not copy an actively changing directory. Capture corresponding uploads at the same cutoff, verify digests and compare restored collection ownership, counts, dimensions and document links. Stop if consistency requires a service change. Encrypt archives with separately managed keys and test decryption in isolation. Keep all artifacts outside Git.

## Evidence boundary

The local rehearsal uses only generated test accounts on PostgreSQL 17. The hosted Supabase project has not been backed up, restored, stamped or modified. Do not point test commands at a hosted database. A production backup is a separate approved operation.

## Local rehearsal

From backend with the Python environment active, install requirements-test.txt and cache MiniLM. On Windows, install the PostgreSQL 17 Windows binary package in the ignored .venv/pg directory using `npm install --prefix .venv/pg --ignore-scripts @embedded-postgres/windows-x64@17.0.0-beta.14`. Run `python ops/postgres_qa.py`. The harness binds a fresh temporary database to loopback, creates synthetic client roles and uses a non-superuser owner. It does not accept an external target.

The migration test downgrades a disposable database to base, creates the legacy layout, inserts a synthetic user and question, simulates client grants, executes the containment SQL and tests access denial. Binary COPY round trips verify exact fixture data. Alembic upgrades, schema checks, downgrade to 0001 and re-upgrade verify account, hash, question and answer preservation. The harness then stops its cluster, copies the cold data directory, starts the copy and verifies revision, fixture and permissions. A cold directory copy works here only with the matching local binaries and a clean shutdown. Never copy a running data directory or apply this method to managed Supabase.

## Approved hosted backup procedure

1. Identify the database, owner, connection target, existing access policies, deployment SHA and storage locations. Confirm retention, encryption, recovery point and recovery time objectives. Freeze writes and background processing. Containment should be handled urgently and separately. Preserve the pre-change grants in restricted incident records.
2. Confirm a restorable managed backup or recovery point and take a separate consistent export of app-owned tables and sequences. Use compatible PostgreSQL client binaries, TLS and private libpq service profiles. The service names below are placeholders. Do not put credentials on the command line. Restrict access to the encrypted backup directory.
3. The following example applies only to the two legacy tables. Include all owned application tables, sequences and the version table for later releases. Verify the dump inventory. Preserve unrelated Supabase schemas separately through provider-supported backups.

```sh
pg_dump --dbname=service=confirmed_source --format=custom --no-owner --no-acl --table=public.users --table=public.chat_history --file=legacy.dump
pg_restore --list legacy.dump
pg_restore --dbname=service=empty_isolated_restore --no-owner --no-acl --single-transaction --exit-on-error legacy.dump
```

4. Verify archive checksums and restore only into an empty, isolated target inaccessible to clients. Record counts, sequence continuity, types, foreign keys, unique emails, orphan counts and UTC interpretation. Compare data via restricted equality checks without exporting rows to logs. Re-establish restrictive permissions explicitly. Test synthetic login and owner isolation, including both client roles. Rehearse migration on the restored copy and record time and errors. A successful dump alone is insufficient.
5. Export private originals separately with a protected owner-to-object manifest, size and digest. Capture model identity, chunk settings and a stopped Chroma volume snapshot or plan a rebuild. Confirm object recovery independently from SQL. No database dump contains document bytes stored externally.

## Legacy files

Run `python ops/legacy_inventory.py` from backend for a local count. One nonempty local PDF candidate was found. Ownership and correspondence to hosted uploads are unknown. No hosted private bucket, authoritative legacy document catalog or recoverable count was found. The earlier reported PDFs cannot be classified as recovered or permanently lost. Avoid restarting an ephemeral service before inventory.

For each available original, require an authoritative user mapping and permission. Quarantine ambiguous items and symlinks. Preserve the source, privately record checksum and ownership, validate MIME and signature, then use the existing authenticated upload flow as the verified owner on staging. Do not copy raw local keys or let a caller select another owner. Reconcile duplicates by owner and checksum, wait for ready status, compare a downloaded checksum for PDFs and verify page citations. Repeat after restart. Keep a manifest of successful new IDs, duplicates, missing sources and failures. Import to production only after separate approval. Request a fresh upload for unrecoverable originals.

## Rollback

Stop writes and cut off traffic to a failing release. Preserve a new snapshot before reverting. Prefer a compatible code rollback with the security changes intact. Otherwise restore a verified backup to a replacement target, reconcile the write gap, reapply restrictive grants and RLS, restore originals and rebuild indexes with the recorded model. Test recovery and switch traffic only after sign-off. Do not reset production, restore a disclosed signing key or re-enable public grants. Revision 0009 intentionally leaves protections in place on downgrade. Earlier destructive downgrades are local rehearsal tools only.
