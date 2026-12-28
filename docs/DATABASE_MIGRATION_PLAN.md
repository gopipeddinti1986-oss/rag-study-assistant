# Conditional database migration plan

**Design only.** Source identity and recovery are blocked. Target is Supabase project eouiezafyxwygghyvszi. No production migration, stamping, storage provisioning or reindexing is authorized.

## Prepare a reversible rehearsal

1. Confirm the [active database](PRODUCTION_DATABASE_INVESTIGATION.md) and obtain verified encrypted snapshots of both source and target, including access controls, sequences and all recoverable documents and vectors. Establish a common cutoff and reconcile later writes. If both point at one database, resolve the visibility mismatch before any import.
2. Restore copies in isolated environments without production credentials, outbound AI calls, email or scheduled jobs. For SQLite, read from the verified backup using its native driver. For PostgreSQL, restore with compatible tools and check schemas, owners and sequence state. Compare the existing Supabase legacy structures with the revisions in backend/migrations/versions. Never stamp an unverified schema.
3. Build an isolated empty PostgreSQL destination through revision 0009 with reviewed prerequisites. Rehearse the upgrade against a separate legacy clone where compatible. If incompatible, use a reviewed, repeatable transformation into the fresh schema. Exercise rollback on disposable clones. Do not overwrite the target's existing account.

## Transfer and reconcile

- Keep a restricted mapping keyed by source system, entity and original identifier. Preserve identifiers where unique and allocate replacements on collision. Remap every dependent key. Make imports idempotent and use transactions with reconciled batches.
- Preserve original email values for joins. Flag normalized duplicates across both datasets for verified ownership review. Never merge on matching email or numeric ID alone. Quarantine ambiguous and orphaned rows without dropping them. Track synthetic QA records separately.
- Transfer supported password hashes intact over the protected path. Verify bcrypt and Argon2id using dedicated fixtures. Upgrade bcrypt after successful authentication. Require verified reset for unsupported formats or legacy passwords over the bcrypt byte limit. Never migrate active bearer tokens. Coordinate session invalidation separately.
- Resolve chat_history.user_email through the original users.email and the mapping. Preserve timestamps with documented timezone assumptions and stable ID ordering. Retain legacy history where supported. When converting, preserve each question and answer as an ordered pair with a source reference and avoid double counting.
- Match numeric upload folders, original email-derived collections and document metadata to the same owner. Quarantine conflicts, missing files and vector-only records. Copy verified files into private owner-scoped storage under opaque keys only after approval. Compare sizes and digests after download. Do not share objects across owners.
- Preserve old vector snapshots. Re-extract verified sources and rebuild the selected index with recorded model, dimensions, chunk settings, page references and owner filters. Compare coverage and citation accuracy with the manifest. Missing originals must remain marked as incomplete.

## Acceptance and rollback

Balance each source count against imported, explicitly reconciled duplicate and quarantined records. Check unique constraints, foreign keys, sequence positions, paired messages, document checksums, chunk ownership and collection counts. Run dedicated login, history, retrieval, citation and cross-owner isolation tests. Repeat import to prove no duplicates. Block release on unexplained differences or failed restore.

Require separate approval for a write freeze, final snapshots, delta reconciliation and cutover. Keep a verified recoverable source independent of Render's ephemeral instance. Before reopening writes, validate health and identity against the intended destination. On failure stop cutover and retain the original service if safe. After new writes, preserve the delta and reconcile it on an isolated copy before an approved switch back. Never roll back to exposed keys or broad client grants. Retain encrypted recovery artifacts under the approved retention policy.
