"""Ingest in small embedding batches. Publish chunk metadata only after all batches succeed."""
import hashlib
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from app.database.models import DocumentChunk
from app.services import embeddings, extraction, storage, vector_store
from app.services.text_splitter import split_text


@contextmanager
def materialize(doc):
    if not doc.object_key.startswith(f"{doc.user_id}/"):
        raise storage.StorageError()
    with TemporaryDirectory() as folder:
        path = Path(folder) / ("source" + Path(doc.filename).suffix.lower())
        with path.open("wb") as target:
            storage.download(doc.storage, doc.object_key, target)
        if doc.checksum:
            digest = hashlib.sha256()
            with path.open("rb") as source:
                for block in storage.blocks(source):
                    digest.update(block)
            if digest.hexdigest() != doc.checksum:
                raise storage.StorageError()
        yield path


def index(doc, email):
    rows, texts, numbers = [], [], []

    def flush():
        offset = len(rows)
        vectors = embeddings.create_embeddings(texts)
        count = vector_store.store_chunks(texts, vectors, doc, numbers, email, offset)
        if count != len(texts):
            raise RuntimeError("Incomplete vector batch")
        keys = vector_store.vector_ids(doc.id, count, offset)
        for page, key in zip(numbers, keys):
            rows.append(DocumentChunk(document_id=doc.id, user_id=doc.user_id,
                                      page=page, vector_key=key, position=len(rows)))
        texts.clear()
        numbers.clear()

    with materialize(doc) as path:
        page_count = 0
        for page_count, text in extraction.pages(path):
            for chunk in split_text(text):
                if chunk.strip():
                    texts.append(chunk)
                    numbers.append(page_count)
                    if len(texts) == embeddings.BATCH_SIZE:
                        flush()
        if texts:
            flush()
    if not rows:
        raise extraction.InvalidDocument("No readable text found in this document.")
    return page_count, rows
