# Sprint 7: Study Workspace

## Delivered

- Added a dashboard list of indexed documents with delete actions.
- Added a recent question and answer history panel.
- Added authenticated `GET /documents`, `DELETE /documents/{filename}`, and `GET /history` endpoints.
- Scoped uploaded PDF files to the current account and added validation for PDF type, size, and readable text.
- Made document re-uploads replace their old chunks so a shorter replacement cannot leave stale indexed content behind.
- Streamed answer tokens from Groq into the chat panel.
- Preserved original PDF page numbers for citations and added an authenticated in-app PDF preview.
- Added an authenticated profile summary to the dashboard.

## Remaining enhancements

- Add multi-turn conversation threads.
