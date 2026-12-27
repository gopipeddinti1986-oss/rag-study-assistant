# RAG Study Assistant

A multi-user study workspace for uploading PDFs, asking questions grounded in their content, and reviewing recent answers. The application uses a React frontend, FastAPI API, per-user Chroma collections, SQLite by default, sentence-transformer embeddings, and Groq for answer generation.

## Features

- Email and password signup with bcrypt password hashing and JWT authentication
- PDF upload with a 25 MB limit and per-user file storage
- Text extraction, chunking, embeddings, and isolated per-user vector collections
- Question answering with source file and page metadata
- Per-user recent question history
- Per-user document list and delete actions
- Environment-based backend settings and frontend API URL

## Requirements

- Python 3.11 or newer
- Node.js 20.19+ or 22.12+ for Vite 8
- A Groq API key for question answering

## Run locally

1. Configure the backend:

   ```powershell
   cd backend
   Copy-Item .env.example .env
   # Set GROQ_API_KEY and replace SECRET_KEY in .env
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

2. In a second terminal, configure and start the frontend:

   ```powershell
   cd frontend
   Copy-Item .env.example .env
   npm ci
   npm run dev
   ```

The UI runs at `http://localhost:5173`; the API and OpenAPI docs run at `http://127.0.0.1:8000` and `/docs`.

## Configuration

Backend settings are read from `backend/.env` or the process environment. See [backend/.env.example](backend/.env.example). Set `CORS_ORIGINS` to a comma-separated list of exact frontend origins. The frontend reads `VITE_API_URL` from `frontend/.env` at build time.

Never commit `.env` files or production credentials. The built-in JWT key fallback is for local development only; set a unique `SECRET_KEY` for every deployment.

## API

| Method | Route | Auth | Purpose |
| --- | --- | --- | --- |
| POST | `/auth/signup` | No | Create an account |
| POST | `/auth/login` | No | Get a bearer token |
| POST | `/upload` | Yes | Upload and index a PDF |
| POST | `/ask` | Yes | Ask a question against the account's documents |
| POST | `/ask/stream` | Yes | Stream an answer with source pages |
| GET | `/documents` | Yes | List the authenticated user's indexed PDFs |
| DELETE | `/documents/{filename}` | Yes | Remove a document and its indexed chunks |
| GET | `/documents/{filename}/file` | Yes | Preview an uploaded PDF |
| GET | `/history?limit=50` | Yes | Read recent questions and answers |
| GET | `/auth/me` | Yes | Read the authenticated user's profile |
| GET | `/` | No | API welcome response |

## Deployment

- Deploy the API with [render.yaml](render.yaml). Add `GROQ_API_KEY` and the deployed frontend URL to `CORS_ORIGINS`.
- Deploy `frontend/` as a Vercel project using [frontend/vercel.json](frontend/vercel.json). Set `VITE_API_URL` to the API URL before building.
- GitHub Actions runs a backend syntax compilation and frontend production build on pushes and pull requests.
- SQLite and Chroma files must live on persistent storage for data to survive host restarts. For production, configure persistent disks or migrate to managed PostgreSQL and a persistent vector store.
- Set `SECRET_KEY`, `GROQ_API_KEY`, and a restrictive `CORS_ORIGINS` in the host's secret/environment settings.

### Supabase PostgreSQL

The API accepts a Supabase PostgreSQL connection URI through `DATABASE_URL`. Copy the **Session Pooler** URI from the Supabase project's Connect panel and add it as a secret environment variable on the API host. SQLAlchemy uses the bundled `psycopg` driver and creates the account and chat-history tables at startup. Do not put the database password in this repository or in frontend variables.

This connection persists accounts and chat history. PDF uploads and Chroma vectors still use local files; they need a separate Supabase Storage and vector-store migration before those records survive a Render restart.

## Project map

- `backend/app/api/`: authentication and RAG/document/history routes
- `backend/app/services/`: text splitting, embeddings, vector storage, retrieval, and LLM calls
- `backend/app/database/`: SQLAlchemy models and database connection
- `frontend/src/`: React routes, auth state, upload, chat, document list, and question history
- `docs/`: sprint notes and technical documentation

Sprint delivery notes: [Sprint 7](docs/Sprint_7.md) and [Sprint 8](docs/Sprint_8.md).

## Known constraints

- PDFs are text-extracted. Scanned/image-only PDFs need OCR before they can be searched.
- PDF bytes and Chroma vectors use local storage on the API service. Render's free instance can lose them after a restart or deploy; accounts and chat history use Supabase PostgreSQL when `DATABASE_URL` points to Supabase.
- AI answers require `GROQ_API_KEY` in the Render environment. Without it, upload and account features can work, but chat returns a configuration error.
- The chat interface streams answers and the dashboard stores recent Q&A entries. Multi-turn conversation threads are not implemented.
- Scanned PDF OCR, conversation threads, and durable PDF/vector storage are not implemented yet.

## License

See [LICENSE](LICENSE).
