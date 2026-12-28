# Authentication and rollout

## 11A.1 immediate containment decision

The expected Supabase project holds one legacy account in a table with a required password hash field. No private fields were retrieved. Both anon and authenticated still have effective SELECT and UPDATE on both legacy tables. RLS remains disabled with zero policies. The earlier full grant inventory follows below. This is a confirmed privilege risk. Internet reachability and any past misuse remain unproven.

**Request separate urgent approval** for a database-only transaction on this project. It can run independently of Render and file recovery once the owner confirms no legitimate client depends on those grants and verifies the backend role retains access. Unresolved routing means independence of application access is not yet assured.

Recheck ACLs including columns, sequences, inherited grants, owners and policies. Review [the transaction](../backend/ops/contain_legacy.sql) to revoke PUBLIC and client privileges on both tables and their ID sequences and enable non-forced RLS. [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) normally excludes the table owner and does not cover TRUNCATE. Verify the precise role and grants before commit. Roll back on residual access or backend denial. After commit verify effective denial, aggregate preservation and dedicated QA continuity. Correct only required backend grants under approval. No change was made. The exposed JWT signing secret remains a separate urgent risk.

## Phase 11A pre-change snapshot

Render service rag-study-assistant-api-aukx runs 46f88cf from main, one free instance without a disk. Its legacy FastAPI uses SQLAlchemy, bcrypt-era login and HS256 bearer tokens with an email subject. The application reads SECRET_KEY at startup. The newer session-version code below is local only. Render lists DATABASE_URL and SECRET_KEY but the connector exposes names only. The legacy code supports local SQLite.

Supabase project eouiezafyxwygghyvszi in eu-west-1 is named RAG Study Assistant. In public, users and chat_history belong to postgres, with RLS and forced RLS off and zero policies. Both ACLs grant postgres, service_role, anon and authenticated arwdDxtm from postgres. users_id_seq and chat_history_id_seq grant those same roles rwU from postgres. No explicit PUBLIC entry was present. Both client roles have effective select, insert, update, delete, truncate, references and trigger permissions. No anonymous record access was attempted.

The live QA signup did not appear in this project's users table. Establish the actual database host, project, schema and backend role with a redacted service-side check before applying the reviewed containment transaction. Effective client denial and backend continuity remain unverified.

## Before release

1. Rotate the previously exposed signing key now. Supply a unique random SECRET_KEY with at least 32 bytes of entropy through the backend secret manager. Use separate values per environment. Never log request bodies, authorization headers or reset links.
2. Set APP_ENV=production, DATABASE_URL and CORS_ORIGINS. Use only trusted HTTPS origins separated by commas, without paths or trailing slashes. Set VITE_API_URL to the HTTPS API base URL. Keep backend secrets out of frontend builds.
3. Configure SMTP_HOST, SMTP_PORT (465 by default), SMTP_FROM, SMTP_USER and SMTP_PASSWORD for authenticated implicit TLS. Set RESET_ORIGIN to the exact frontend origin on the allowlist. Verify delivery and outbound mail access with a staging mailbox. A generic 202 means the request was accepted. Failed background delivery logs a generic error and has no automatic retries.
4. Back up and rehearse the [database procedure](DATABASE.md) before running these commands from backend on a versioned database. Review grants and policies on all Supabase tables. Confirm anonymous and ordinary Data API clients cannot read account data, hashes or history.

```sh
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

Expect revision 0009. Follow the [secret rotation procedure](SECRET_ROTATION.md) and [urgent containment plan](PRODUCTION_REMEDIATION.md). Coordinate API and web releases. Users must sign in again after rotation.

## Authentication decisions

- New and reset passwords require 15–128 characters and pass a basic predictability check. Argon2id uses 32 MiB, three iterations and one lane. Legacy bcrypt hashes upgrade after successful login. Legacy passwords exceeding 72 UTF-8 bytes require recovery.
- Login accepts form fields username (email) and password. Duplicate signup retains the existing 400 response and reveals whether an address is registered. Account creation does not verify mailbox ownership.
- Access JWTs require HS256, issuer, audience, account ID, email, session version, unique token ID, token type, issued time and expiry. Lifetime is 1–60 minutes. No refresh tokens. POST /auth/logout revokes all sessions for the account on subsequent requests. In-flight streams may finish.
- The browser keeps the bearer token in sessionStorage. Script injection can still read it. Authentication uses explicit Authorization headers without cookies, so there is no automatically attached session credential for CSRF. Revisit CSRF if cookie authentication is added.
- POST /auth/forgot-password takes email. Only a digest of the latest link token is stored. The web page reads the URL fragment and clears it. POST /auth/reset-password accepts token and password. Redemption is atomic, expires in 15 minutes and revokes existing sessions.
- GET and PATCH /auth/me read the current account and update only its name. All users have the same privileges. Files use the authenticated numeric ID, vectors and legacy history use the account email, and conversation access is scoped through OwnedRepository. The conversation routes verify thread ownership, the selected document and the original standalone question before continuing. Clean up storage before reusing identifiers or restoring databases.
- Limiters use process memory. Per minute, each client IP has 180 general requests, 10 per public auth route and 30 combined upload, preview, retry, question and conversation stream requests. Login permits six attempts per email per minute. Recovery permits three per email per 15 minutes. HTTP 429 includes Retry-After. Configure trusted proxy addresses and verify observed client IPs. Use shared limits before scaling across workers. Restarts clear counters.

## Verification

Run `python -m pytest tests -q` using [isolated test settings](DATABASE.md). Run `python -m bandit -r app check_user.py` with Bandit installed. B106 on token_type refers to the public OAuth bearer scheme. B404 and B603 concern the Tesseract subprocess. Use a trusted executable path and language configuration. OCR supplies image data via stdin with a timeout and no shell. Verify login, recovery links, profile changes, logout across devices, proxy limits and ownership with two staging accounts. Automated tests simulate SMTP, vector storage and AI services. They do not establish production security.
