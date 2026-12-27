# Project Retrospective

The project grew from a PDF upload and retrieval prototype into a multi-user React and FastAPI application. The strongest learning areas were authentication, embedding generation, vector search, API integration, and deployment configuration.

## What went well

- The application has a clear separation between UI, API routes, and retrieval services.
- JWT authentication and per-user vector collections provide a foundation for data isolation.
- Local setup and hosting configuration are documented with environment-based settings.

## Improvements to make next

- Track original page numbers while chunking so citations point to exact PDF pages.
- Add automated coverage for auth, upload validation, ownership boundaries, and document deletion.
- Add OCR for scanned PDFs and streaming for long answers.
- Move production state to managed persistent services before scaling beyond one API instance.
