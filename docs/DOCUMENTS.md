# Document ingestion and recovery

## Setup

1. Back up the database, Chroma directory and existing uploads. Follow [the database guide](DATABASE.md) to identify unversioned installations. From backend, install requirements and run the following on a disposable staging copy first.

```sh
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

2. Revision 0004 introduces document processing. Confirm revision 0005 after the [retrieval upgrade](RAG.md) and reindex existing documents. Earlier catalog rows remain local and have no checksum until re-uploaded. Files only represented in Chroma need re-upload from their originals. Preserve existing data until previews, retrieval and account ownership have been checked. Downgrade to 0003 requires processing or removing records without page counts and loses storage type and queue metadata. Restore a matching backup for rollbacks involving remote files.
3. Create a private Supabase Storage bucket named `study-documents` with a limit of at least 25 MiB. Allow the four MIME types in `app/services/extraction.py`. Keep direct client access disabled. Set these variables only on the backend.

| Setting | Value |
| --- | --- |
| DOCUMENT_STORAGE | supabase in production. Local development defaults to local. |
| SUPABASE_URL | HTTPS project URL without a path |
| SUPABASE_STORAGE_BUCKET | Name of the private bucket |
| SUPABASE_SERVICE_ROLE_KEY | Backend service role JWT from the project's secret manager. Keep it out of Vite, logs, screenshots and Git. |
| OCR_LANGUAGE | eng by default. Install matching Tesseract language packs. |
| CHROMA_DIR | Persistent writable location. Losing it requires reindexing. |

4. Install Tesseract on the host and verify `tesseract --list-langs` in the API environment. Use a trusted PATH. Ensure the host has temporary disk space, the embedding model and memory for OCR and embeddings. The Render blueprint alone does not install Tesseract or persist Chroma.
5. Run one API process with one worker per database. Avoid overlapping restarts. Set an ingress body limit allowing 25 MiB plus multipart overhead. The API checks declared size and counts actual file bytes after multipart spooling. Use an upstream limit even for requests without Content-Length.

## Lifecycle

- POST /upload accepts a multipart file field named file. Extension and MIME must agree. Validation checks PDF magic, Office ZIP contents and XML declarations, or decodable UTF-8 text. Invalid signatures are rejected immediately. Corruption or blank pages discovered during processing produce failed jobs.
- The backend hashes in 256 KiB blocks and stores originals under an owner ID and random UUID. Same bytes under another name or an occupied filename return 409 for that owner. Rename different content or deliberately delete the old document first.
- A 202 response confirms storage and queueing. GET /documents exposes queued, processing, ready, failed, deleting and delete_failed states. Background tasks claim queued rows atomically and serialize processing. On startup interrupted processing is requeued and interrupted deletes become retryable. Multiple replicas require a shared worker lease before scaling.
- Workers download to temporary files, verify checksums and process batches of 32 chunks by default. Only ready documents are eligible for retrieval. POST /documents/{filename}/retry accepts failed or ready documents. Reindexing temporarily takes the document out of search.
- Preview PDF originals inline. Other formats provide plain text through GET /documents/{filename}/file?page=1. PPTX uses presentation order. DOCX uses explicit or rendered page breaks and cannot reproduce Word layout. TXT uses 4,000-character sections. Office images are not OCR inputs. Image-only PDF pages use Tesseract with a 45-second timeout per page. Maximum 1,000 pages or sections and four million extracted characters.
- DELETE /documents/{filename} removes vectors, the stored object and SQL metadata including chunk references. Repeat deletion after delete_failed. A failed cleanup cannot be searched. Storage, Chroma and SQL have no shared transaction. After crashes, reconcile objects with catalog keys and inspect orphan warnings. Never remove objects based on filename alone.

## Verification

Run `python -m pytest tests -q` with the isolated database settings in DATABASE.md. Test fixtures simulate the [Supabase storage API](https://github.com/supabase/supabase-js/blob/master/packages/core/storage-js/src/packages/StorageFileApi.ts), embedding model and vector collections. The scan test uses real Tesseract when available and a test substitute otherwise.

Before release, check uploads of all four formats against a private staging bucket, verify anonymous access is denied, test a 25 MiB upload, restart the API, inspect source previews and confirm removal of both objects and vectors with two independent accounts. Check [standard upload guidance](https://supabase.com/docs/guides/storage/uploads/standard-uploads) when testing larger files. Interrupted transfers require uploading again. Processing retries reuse the stored original.
