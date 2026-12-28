# Release candidate API

Use FastAPI's /docs and /openapi.json on a local or staging instance for field-level schemas. The deployed legacy API differs. Send a bearer token in the Authorization header except where marked public. No user ID is accepted to select another account. Use JSON unless a different encoding is listed.

## Account and status

| Method and path | Contract |
| --- | --- |
| GET / and GET /health | Public welcome and liveness. Health does not check dependencies. |
| POST /auth/signup | Public. Supply name (3–50 characters), email and password (15–128 characters with strength checks). Duplicate email returns 400. |
| POST /auth/login | Public URL-encoded username (email) and password. Returns access_token and token_type. |
| GET /auth/me, PATCH /auth/me | Read profile or change name. |
| POST /auth/logout | Invalidate all current sessions, 204. |
| POST /auth/forgot-password | Public email request, generic 202. Delivery requires SMTP. |
| POST /auth/reset-password | Public single-use token and replacement password. Invalidates sessions. |

## Documents and chat

| Method and path | Contract |
| --- | --- |
| POST /upload | Multipart file field named file. PDF, DOCX, PPTX or UTF-8 TXT up to 25 MiB. Returns queued metadata, 202. |
| GET /documents | Poll documents until ready or failed. Check error and needs_reindex. |
| GET /documents/{filename}/file | URL-encode the filename. Returns inline PDF or extracted text for the requested page (default 1). |
| POST /documents/{filename}/retry | Requeue ready or failed documents, 202. |
| DELETE /documents/{filename} | Remove original, catalog entry and vectors. Previously saved material and quotations remain. |
| POST /ask, POST /ask/stream | Question up to 4000 characters. Optional document_id, page and top_k (1–20). JSON or event stream. |
| GET /history | Legacy questions, limit 1–100. |
| POST /conversations, GET /conversations | Create with optional title, document_id or history_id. List by offset and limit (1–50). |
| PATCH /conversations/{key}, DELETE /conversations/{key} | Change title or source scope, or delete thread and messages. |
| GET /conversations/{key}/messages | Optional before and limit (1–100). Returns ordered messages and next_before. |
| POST /conversations/{key}/messages/stream | Send question and current revision. Handle token, sources, done and error events. Require done for success. Reload after revision conflict. |

See [conversation contracts](CONVERSATIONS.md) for continuation behavior.

## Study tools and progress

| Method and path | Contract |
| --- | --- |
| POST /learning/generate | Send kind, 1–4 document_ids and applicable options. Kinds are quiz, practice, summary, notes and flashcards. Returns saved material, 201. |
| GET /learning/{kind}, GET /learning/{kind}/{key} | List by offset or retrieve one material. |
| GET /learning/notes/{key}/export | Download plain text. |
| POST /learning/quiz/{key}/attempts | Send answers and self_marks for descriptive questions. Returns updated material, 201. |
| PATCH /learning/cards/{key}, POST /learning/cards/{key}/review | Edit front and back, or record boolean correct. Early repeat reviews return 409. |
| GET /analytics | Counts, scores, topic groups and reviews. Optional inclusive UTC start and end in YYYY-MM-DD. |
| GET /analytics/activity | Same date filters and offset plus limit (1–50). Continue with next_offset until null. |

See [study tools](LEARNING_TOOLS.md) and [metric definitions](DATABASE.md#learning-analytics). Handle 401 by signing in again, 404 for unavailable records, 409 for conflicts, 413/415/422 for upload or validation errors, 429 with Retry-After and 503 for dependency failures. Streaming clients must also inspect error events after HTTP 200.
