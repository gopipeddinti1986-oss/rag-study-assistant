# Architecture

## Request flow

1. React sends signup, login, upload, question, document, and history requests through the shared Axios client.
2. Login returns a signed JWT. Protected API requests carry it as a bearer token.
3. FastAPI validates the token and resolves the account before accessing documents or chat records.
4. Upload validates and extracts PDF text, splits it into chunks, creates sentence-transformer embeddings, and stores them in the account's Chroma collection.
5. A question retrieves the closest chunks from that same collection and sends them as context to Groq. The question and answer are saved against the authenticated account.

## Storage boundaries

- SQLite stores users and chat history. `DATABASE_URL` selects the database.
- Chroma stores embeddings under `CHROMA_DIR`. Collection names are derived from a SHA-256 digest of the account email.
- Uploaded PDF bytes are stored below `UPLOAD_DIR/<user id>/`.
- Document deletion removes the matching vectors and the corresponding account-local file.

## Configuration

`backend/app/config.py` reads environment variables and `.env`. The frontend reads `VITE_API_URL` at build time. CORS origins are explicit and comma-separated.

## Production notes

The included Render configuration starts the API and the Vercel rewrite supports client-side routes. Configure persistent storage for the SQLite database, Chroma data, and uploaded PDFs. For horizontally scaled deployments, use managed database and vector storage rather than local disk. Keep all secrets in the hosting provider's environment settings.
