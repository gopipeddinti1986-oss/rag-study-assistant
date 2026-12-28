# Phase 11A production baseline

The existing Render build 46f88cf returned HTTP 200 for health. A dedicated synthetic registration returned the expected identity. Two logins returned tokens accepted by /auth/me with HTTP 200, and the first token remained valid on retest. Unauthenticated /auth/me, /history and /documents each returned 401. One dedicated account remains on the live service. Test credentials were protected with Windows user-scoped encryption in the local temporary directory for a subsequent rotation check.

Supabase primary counts were one user and zero history entries before and after registration. Repeated aggregate checks returned zero matching QA accounts. No real profiles, hashes or message bodies were retrieved. A bounded Render log sample of up to 100 entries had no matches for the checked bearer token, JWT, password parameter or PostgreSQL credential patterns. This cannot establish absence of secrets from every log.

No post-change tests ran. Direct client denial, record preservation across a change, old-token rejection and post-rotation login remain open.

# Phase 11 verification

The following supersedes the historical results below. Tests ran locally without production mutations.

| Check | Observed outcome |
| --- | --- |
| SQLite, isolated, full suite | 71 passed in 46.96 s |
| PostgreSQL 17, isolated, full suite | 71 passed in 35.21 s on the final run. Fresh non-superuser owner. Same tests as SQLite. |
| Legacy migration and recovery | Binary COPY comparisons, downgrade, upgrade, Alembic check and stopped-cluster restore passed. Restored revision 0009, synthetic user, hash, answer and anonymous denial verified. |
| Permission checks | Real PostgreSQL client roles denied access after containment. Temporary SELECT still returned zero rows under RLS. API cross-user checks passed. |
| Secret and environment checks | Token replacement invalidated the old signature. Local config-only run accepted a synthetic production environment and rejected missing signing and Groq keys, wildcard CORS, SQLite and local production storage. No external calls. |
| Storage and ingestion | Local file persistence, owner mismatch rejection, deletion, PDF, Office, retry and restart tests passed. Supabase transport simulated. Tesseract 5.5.3 processed a real generated image-only PDF. |
| Embeddings and vectors | Real cached MiniLM, Chroma and local PostgreSQL WebAssembly pgvector passed the [comparison](VECTOR_STORAGE_COMPARISON.md). No hosted vector test. |
| Dependency consistency | Removed undeclared pymupdf4llm and pymupdf-layout extras from the project virtual environment. pip check clean. Linux x86-64 Python 3.11.9 CPU wheel resolution passed with uv. Runtime tests used Windows Python 3.13. Docker build unavailable. |
| Security scans | Bandit found three low findings, B106 bearer token type and B404/B603 Tesseract subprocess. No medium or high findings reported. npm audit reported zero. A 235-blob history scan found one historical SECRET_KEY candidate. No full Python advisory audit. |
| Frontend | 7 Node and 8 Vitest tests passed. Lint passed. Production build completed in 2.38 s. No TypeScript checker configured. |
| Playwright | 7 mocked API checks passed in 22.4 s. Integrated release journey passed in 9.8 s with real local API, persistence, extraction and retrieval, simulated generation. |

Both database suites emitted the existing TestClient deprecation warning. The integrated local sample measured 14.60 s for model load, 4.69 s from upload click to ready including polling and 39.06 ms retrieval. Timings are individual observations. No live generation or SMTP delivery was tested. Supabase checks used metadata only. The current hosted Render and Vercel builds do not contain this candidate.

Use the repeat instructions below, plus [PostgreSQL rehearsal](BACKUP_AND_RECOVERY.md) and [vector experiment](VECTOR_STORAGE_COMPARISON.md). From backend run `python ops/history_scan.py`, `python ops/legacy_inventory.py`, `python -m pip check` and `python -m bandit -r app`. Keep credential findings private.

# Phase 10 historical results

The release candidate is a modified local checkout based on 46f88cf. These results apply to that working tree. No production accounts or user files were used in testing.

## Final runs

| Check | Result | Scope |
| --- | --- | --- |
| Python compilation | Pass | app and migrations |
| Isolated SQLite pytest | 66 passed in 64.36 s | Full suite including opt-in MiniLM evaluation |
| Disposable PostgreSQL 17 pytest | 66 passed in 42.31 s | Same cases, including legacy migration, downgrade, upgrade, schema check, pooling and RLS checks |
| Standalone offline smoke | Pass | JWT, password hashing, three 384-dimensional embeddings, academic retrieval |
| Node tests | 7 passed | Streams, errors and learning components |
| Vitest / Testing Library | 8 passed | Registration fields, routing, empty chat, errors, documents, chat, quizzes and analytics |
| ESLint and Vite | Pass | Final local build 1.08 s. No configured TypeScript checker. |
| Playwright with mocked HTTP | 7 passed | Edge, keyboard focus, selected axe checks, 390 and 820 px layouts, themes, documents, chat, quiz and analytics |
| Playwright with local API | 1 passed in 9.5 s excluding startup | Built SPA, FastAPI, temporary SQLite, local originals, real MiniLM and Chroma. Only generation was substituted. |
| npm audit | Reported zero known vulnerabilities | Frontend dependency tree at check time |
| pip check | Failed | Extra pymupdf4llm and pymupdf-layout 2.3 packages require PyMuPDF 2.3. Installed PyMuPDF is 1.28.2. Neither extra is declared. A clean target build remains necessary. |

Backend coverage includes registration, password policy, revocation, token claims, recovery, CORS, throttling, owner isolation, validation, PDF lifecycle, Office formats, simulated OCR, retry, vector cleanup, stream interruption, learning schemas, quiz scores, review history, analytics and errors. The two database runs exercise the same cases. FastAPI TestClient raised an httpx deprecation warning. No Python advisory scan was completed.

## Integrated browser evidence

The release spec registered and logged in a new user, checked dashboard loading, uploaded a single 35-byte TXT document, waited for indexing, submitted a question, opened its cited passage, and reloaded to verify the saved turn. It generated and submitted a true/false quiz, reviewed a flashcard, generated and exported notes, checked activity and review counts, deleted the document and signed out. Generated responses were deterministic fixtures conditional on the retrieved passage. The browser did not test a real Groq response, SMTP delivery, hosted persistence or a large PDF.

Initial execution exposed a crash on a first visit to chat. An empty history had no messages array. The corrected loader initializes it and the new component regression and full journey passed. Earlier concurrent runs exhausted Windows resources during Torch import and Node process startup. A terminal disconnection lost one rerun. Serial reruns above supersede those attempts. The first local browser launcher used an incompatible Windows path, corrected in the test config. A standalone smoke run with a blank test URL failed before imports and passed with an explicit in-memory SQLite URL.

## Observed timings

Single successful local integrated run, one account and one short passage. No throughput, percentile, concurrency or production SLA claims.

| Observation | Time |
| --- | ---: |
| Cached model load into process | 17,646.97 ms |
| Signup navigation to load event | 130.4 ms |
| Upload click to visible ready badge, including polling | 4,666 ms |
| Document embedding batch | 55.19 ms |
| Query embedding | 31.72 ms |
| Retrieval including query embedding | 68.08 ms |
| SQLite quiz aggregate cursor execution, excluding fetch | 0.834 ms |
| Browser analytics request | 105.3 ms |
| Public legacy Vercel root, one HTTP request | 598.7 ms |
| Public legacy Render health, one successful repeat | 396.0 ms |

The separate 10-question academic fixture at k=3 measured retrieval mean 22.17 ms and maximum 28.61 ms. Precision was 0.8333, recall and recall@3 were 1.0, MRR was 1.0 and one unanswerable case was rejected. Citation correctness was 0.7857 over 14 citations. Extractive faithfulness was 1.0 using supplied passages as answers. These numbers do not measure LLM performance. Live LLM latency remains unknown.

## Repeat locally

Use a fresh backend virtual environment in backend/.venv. From backend with it active, install requirements-test.txt. Pre-cache the configured model in a trusted development environment. The following PowerShell commands use isolated SQLite. Never direct pytest at an existing database.

```powershell
Remove-Item Env:TEST_DATABASE_URL -ErrorAction SilentlyContinue
$env:HF_HUB_OFFLINE = "1"
$env:RUN_RAG_EVAL = "1"
python -m compileall -q app migrations
python -m pytest -q -rs
python -m evaluation.run
```

Repeat pytest using a new empty loopback PostgreSQL database named with the rag_test_ prefix in TEST_DATABASE_URL. The migration tests downgrade to base. Follow [database instructions](DATABASE.md) and use a dedicated test principal. Do not use a hosted connection.

From frontend, run npm ci, npm test, npm run lint, npm run build, npx playwright install chromium, npm run test:e2e and npm run test:release sequentially. Windows uses Edge if available. The release test binds loopback ports 5194 and 8194, builds separately under test-results-build and creates synthetic data in a fresh system temporary directory. The ordinary browser suite uses port 5183. The release server is test-only. Do not configure it as a hosted entry point.
