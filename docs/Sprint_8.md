# Sprint 8: Deployment Readiness

## Delivered

- Backend configuration now reads database, JWT, CORS, upload, and Chroma paths from environment variables.
- The frontend API base URL is configurable with `VITE_API_URL`; login, signup, and dashboard calls share one API client.
- Added backend and frontend environment examples, Render service configuration, and a Vercel SPA rewrite.
- Added architecture and API documentation and refreshed setup/deployment guidance in the README.
- Added per-user document listing/deletion and recent Q&A history to close the Sprint 7 dashboard loop.
- Added PDF type/size checks, user-scoped upload paths, empty-document handling, and stable hashed vector IDs.

## Verification checklist

- Install backend dependencies and start FastAPI.
- Install frontend dependencies and run the production build.
- Sign up, sign in, upload a text PDF, ask a question, inspect history, and delete the PDF.
- Verify two accounts cannot see or delete each other's documents or questions.
- Set the production secrets, CORS origin, API URL, and persistent storage before deploying.

Live hosting and account-specific checks require the owner's hosting credentials and production environment values.
