# Current Architecture

This describes the repository as inspected for Phase 1. It is a snapshot, not a target architecture. See [PROJECT_AUDIT.md](PROJECT_AUDIT.md) for findings and checks.

## System view

```mermaid
flowchart LR
  Browser[React SPA on Vercel]
  API[FastAPI on Render]
  DB[(SQLite locally / PostgreSQL when DATABASE_URL is set)]
  Files[(Local UPLOAD_DIR)]
  Chroma[(Local persistent Chroma directory)]
  Embed[SentenceTransformers all-MiniLM-L6-v2]
  Groq[Groq chat completions]

  Browser -->|Axios JSON, form data, bearer JWT| API
  Browser -->|fetch + SSE for /ask/stream| API
  API --> DB
  API --> Files
  API --> Embed
  Embed --> Chroma
  API --> Chroma
  API --> Groq
```

In deployed production, Supabase PostgreSQL is configured through Render's `DATABASE_URL`; the database contains only `users` and `chat_history`. Uploaded PDF bytes and Chroma vectors are separate local files, not Supabase records or buckets. The diagram intentionally shows that split.

## Frontend structure

- `src/main.jsx`: React root, StrictMode, BrowserRouter and AuthProvider.
- `src/App.jsx`: `/`, `/login`, `/signup`, wildcard routes.
- `src/context/`: token state and `useAuth` hook.
- `src/api/api.js`: Axios instance, bearer-token interceptor, auth/document/profile/history calls; streaming chat uses native `fetch` and an SSE parser.
- `src/pages/`: dashboard, login and signup.
- `src/components/`: protected route, dashboard header, upload panel and chat panel.
- `src/layout/`: app wrapper plus a legacy/unused header component.
- `src/styles/global.css`: Tailwind import and global design primitives.
- Vite builds static assets; `vercel.json` rewrites SPA routes to `index.html`; `VITE_API_URL` is injected at build time.

## Backend structure

- `app/main.py`: FastAPI app, imports routers, calls SQLAlchemy `create_all()` during import, configures CORS, registers `/health`.
- `app/api/auth.py`: signup, login, profile.
- `app/api/routes.py`: root, upload, question answering/stream, documents, PDF preview and history.
- `app/auth/`: Passlib bcrypt and HS256 JWT functions/dependency.
- `app/schemas/`: user creation and ask request validation.
- `app/database/`: engine/session/base and `User` + `ChatHistory` SQLAlchemy models.
- `app/services/`: PDF text chunking, cached SentenceTransformer, Chroma storage/retrieval, Groq calls and chat-history write.
- `app/config.py`: environment variables via python-dotenv.

Handlers currently coordinate service, persistence and file work directly. No repository layer, application service/use-case layer, Alembic setup, object-storage adapter, or vector-store interface is present.

## Data flow: signup and protected requests

1. Frontend sends JSON to `/auth/signup`; backend validates `UserCreate`, bcrypt-hashes the password and inserts `users` row.
2. Frontend sends URL-encoded OAuth2 fields to `/auth/login` (`username` is the email); backend verifies hash and signs an HS256 token containing the email as `sub` and expiry.
3. Frontend stores token in browser localStorage. Axios interceptor or streaming fetch adds `Authorization: Bearer ...`.
4. `get_current_user` decodes token, reads `sub`, and queries `users` by email. It returns 401 for invalid token or missing user.
5. Most document and history endpoints use this dependency for user scoping.

There is no refresh or revocation endpoint and no frontend behavior that clears a token on API 401.

## Data flow: PDF and RAG

1. `POST /upload` checks basename extension, 25 MiB byte limit and PDF magic bytes; PyMuPDF extracts text one page at a time.
2. Each page is divided into fixed 500-character segments, tagged with the page number, and encoded by the lazily loaded `all-MiniLM-L6-v2` model.
3. Vector collection name is a truncated SHA-256 of the account email. Per-file IDs are a filename hash plus chunk index; metadata stores filename/page.
4. Chroma local persistence stores text, vector and metadata. PDF bytes are written to `UPLOAD_DIR/<user id>/<filename>` after vectors are added.
5. `/ask` or `/ask/stream` retrieves up to five chunks for the current user and builds a prompt for Groq model `llama-3.3-70b-versatile`.
6. The stream path emits SSE events (`sources`, `token`, `done`, or `error`) and writes a completed prompt/answer pair to SQL `chat_history`.

The relational database does not record document metadata or chunk ownership. The email-keyed Chroma collection and user-ID file path are the ownership stores for those artifacts.

## Persistence and deployment

| Data | Local development | Current hosted shape | Durable across Render free restart/deploy? |
| --- | --- | --- | --- |
| User accounts | SQLite default | Supabase PostgreSQL when configured | Yes, if active `DATABASE_URL` remains Supabase and credentials/schema are valid |
| Q&A history | SQLite default | Supabase PostgreSQL | Yes, under the same condition |
| PDF bytes | `backend/uploads` | Render `UPLOAD_DIR` local path | No |
| Text chunks/vectors | `backend/database/chroma` | Render `CHROMA_DIR` local path | No |
| Embedding model files | SentenceTransformers cache | Runtime/build cache-dependent | Not guaranteed; can require download/load on new instance |
| Groq key | process environment | Render secret variable | Key availability is configuration dependent |

Render root Blueprint uses Python 3.11.9 and starts Uvicorn on `0.0.0.0:$PORT`. Vercel serves a separate static frontend. The root Render Blueprint and `backend/render.yaml` differ; root is the configured source in the deployment history described by this project.

## Current relational model

```mermaid
erDiagram
  USERS ||--o{ CHAT_HISTORY : owns
  USERS {
    int id PK
    string name
    string email UK
    string hashed_password
    datetime created_at
  }
  CHAT_HISTORY {
    int id PK
    string user_email FK
    text question
    text answer
    datetime created_at
  }
```

Both timestamps currently use naive `datetime.utcnow` defaults. Other requested Phase 2 concepts (documents, chunks, conversations/messages, quizzes, attempts, flashcards, notes and progress) do not exist in this model.

## API contract inventory

| Method/path | Request/response outline | User scope |
| --- | --- | --- |
| `GET /`, `GET /health` | JSON status/welcome | Public |
| `POST /auth/signup` | JSON name/email/password -> message/user | Public |
| `POST /auth/login` | URL-encoded username/password -> JWT | Public |
| `GET /auth/me` | account fields | current JWT user |
| `POST /upload` | multipart field `file` -> PDF statistics | current JWT user |
| `POST /ask` | JSON question -> answer and source list | current JWT user |
| `POST /ask/stream` | JSON question -> SSE source/token/done/error events | current JWT user |
| `GET /documents` | JSON list of filenames/chunk counts | current JWT user |
| `DELETE /documents/{filename}` | JSON removal summary | current JWT user |
| `GET /documents/{filename}/file` | PDF response | current JWT user |
| `GET /history?limit=` | JSON recent history | current JWT user |
