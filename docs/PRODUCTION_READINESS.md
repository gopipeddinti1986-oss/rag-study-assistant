# Production readiness

**NO-GO · 29 December 2026.** The existing Render backend at 46f88cf uses SQLite according to the operator. The exact path and current row counts remain unknown. The separate Supabase project cannot establish recovery of live accounts. Render acknowledged the escalation with a delay notice. No usable export, production restore test or cutover has been verified.

## Blocking conditions in order

1. Preserve the live SQLite database including WAL, uploads and Chroma before any restart, environment save, blueprint sync or push that could trigger deployment. Existing owner APIs cannot export password hashes, a complete history or raw vectors. A profile, at most 100 recent history entries and accessible named originals are partial evidence. If Render cannot export, stop for an explicit decision on remaining data loss. Follow the [recovery procedure](DEPLOYMENT_GUIDE.md).
2. The disclosed signing key remains a live risk. After recovery, rotate it, invalidate sessions and test old and new tokens. Prior containment enabled RLS and removed client table, column and sequence access on the separate Supabase legacy data. Counts held at one user and zero history rows. Recheck privileges after migration. Review historical access. A previously tracked upload was removed from the local Git index and preserved on disk. Check historical exposure separately.
3. Verify independent destination backup and restore, reconcile account conflicts and files, rehearse migration 0009 and vector installation on a restored clone, then confirm ownership, hashes and citations. No production migration or file transfer has occurred.
4. Verify the actual Docker build, hosted application database connection, mail delivery, resource headroom and controlled restart. Keep automatic promotion blocked. Review all pending files and matching UI/API versions before release. Verify logs, CORS, old account access and durable data after deployment. No new recurring infrastructure was purchased. Existing invoices and usage charges remain unverified.

## Isolated evidence

| Check | Result and scope |
| --- | --- |
| Backend | 77/77 on temporary SQLite and 77/77 on local PostgreSQL 17. Migration tests and a stopped-cluster restore verified revision 0009, synthetic legacy data and ACL. A Starlette test-client deprecation warning remains. |
| Frontend | 7 Node and 8 Vitest tests passed. Lint and build passed. Playwright passed all 7 mock journeys and one integrated local release journey. An earlier overlapping run failed Argon2 allocation and lost the Vite server. Both suites passed sequentially. |
| Integration | Local API and browser used real Groq and isolated private Supabase Storage. Verified file access denial, integrity, retry, deletion, chat, learning tools and analytics. The QA bucket was empty after cleanup. Tesseract processed a scanned PDF. The local browser journey used a captured reset message. A separate isolated FastAPI forgot-password request sent one real QA email. Resend accepted it and marked it delivered in the dashboard. The receipt API returned 401. Inbox placement and the production reset link remain unverified. |
| Retrieval | Local PostgreSQL 16 with native pgvector exercised isolation, reindex, reconnect and delete. Hosted QA vector 0.8.2 synthetic SQL found all expected top-three evidence and rejected 5 unsupported questions. The hosted application SQL connection remains untested. Chroma and native offline results matched on 28 questions with 89.13% precision, 100% recall@3 and MRR 1. |
| Runtime | Linux ONNX API processes peaked at 240.2 and 230 MiB across a restart using 76 chunks and nine searches at concurrency three. The hosted-provider browser run reached 238.8 MiB locally. These measurements exclude Render platform overhead. Docker was unavailable. |
| Security checks | Clean runtime dependency checks and audit, frontend production audit and medium-or-higher severity and confidence Bandit scan reported no findings. The separate full development dependency audit flagged 26 entries across five packages. Keep those dependencies outside the production image and review them independently. |

## Groq evidence

The post-fix run completed 28 synthetic questions with 23 live Groq responses, resuming from nine saved responses after an interruption. Mean successful provider time was 0.46 seconds excluding quota waits. Retrieval precision was 89.13%, recall was 100%, MRR was 1 and all five unsupported questions were rejected before generation.

All 27 returned citations matched retrieved excerpts and expected sources. Of the 23 answerable questions, 22 cited every expected page. Case 26 cited Boyle's law but omitted the ideal gas law passage. The parser accepted the adjacent JSON comparisons. Source matching does not establish factual accuracy of every claim.

These checks use synthetic data. Neither an isolated restore nor an API health response proves recovery of production records.
