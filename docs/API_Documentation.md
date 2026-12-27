# API Documentation

The FastAPI OpenAPI page is available at `/docs` when the backend is running.

`GET /health` is a public lightweight readiness check for hosting providers.

Protected endpoints expect `Authorization: Bearer <access_token>`.

## Authentication

### `POST /auth/signup`

JSON body: `{ "name": "Ada", "email": "ada@example.com", "password": "..." }`.

### `POST /auth/login`

Form body fields: `username` (email) and `password`. Returns `access_token` and `token_type`.

## Documents and questions

### `POST /upload`

Multipart form field `file`. Accepts PDF files up to 25 MB. Returns filename, page count, character count, and indexed chunk count.

### `POST /ask`

JSON body: `{ "question": "What are the main ideas?" }`. Returns the question, generated answer, and source filename/page metadata. Returns 404 when the account has no indexed text documents.

### `POST /ask/stream`

Uses the same JSON body and authentication. Returns Server-Sent Events: a `sources` event first, one `token` event per generated text fragment, followed by `done` (or `error`). The browser client streams these tokens into the chat panel.

### `GET /documents`

Returns the authenticated account's indexed filenames and chunk counts.

### `DELETE /documents/{filename}`

Removes the named document's indexed chunks and stored PDF for the authenticated account.

### `GET /documents/{filename}/file`

Returns the authenticated account's PDF bytes for in-app preview.

### `GET /history?limit=50`

Returns the authenticated account's most recent questions and answers. `limit` is capped at 100.

### `GET /auth/me`

Returns the authenticated account's name, email, ID, and account creation date.
