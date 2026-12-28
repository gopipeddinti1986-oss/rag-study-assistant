"""Private object storage. All keys come from the authenticated catalog."""
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.config import ENVIRONMENT, UPLOAD_DIR

LIMIT = 25 * 1024 * 1024
BLOCK = 256 * 1024


class StorageError(Exception):
    pass


def backend():
    kind = os.getenv("DOCUMENT_STORAGE", "supabase" if ENVIRONMENT == "production" else "local")
    if kind not in {"local", "supabase"} or (ENVIRONMENT == "production" and kind != "supabase"):
        raise StorageError()
    return kind


def local_path(key):
    path = UPLOAD_DIR / key
    if (len(Path(key).parts) != 2 or not Path(key).parts[0].isdigit()
            or path.parent.is_symlink() or path.is_symlink()
            or path.resolve().parent.parent != UPLOAD_DIR):
        raise StorageError()
    return path


def client(key):
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "study-documents")
    secret = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.netloc != parsed.hostname
            or (ENVIRONMENT == "production" and not re.fullmatch(r"[a-z0-9]{20}\.supabase\.co", parsed.hostname))
            or parsed.path or parsed.query or parsed.fragment or not secret
            or not re.fullmatch(r"[a-z0-9_-]+", bucket)
            or not re.fullmatch(r"[0-9]+/[a-f0-9]{32}[.](pdf|docx|pptx|txt)", key)):
        raise StorageError()
    headers = {"apikey": secret}
    if not secret.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {secret}"
    return httpx.Client(base_url=f"{url}/storage/v1/object/", timeout=45,
                        trust_env=False, follow_redirects=False, headers=headers), bucket


def blocks(source):
    while block := source.read(BLOCK):
        yield block


def put(kind, key, source, mime, size):
    source.seek(0)
    if kind == "local":
        path = local_path(key)
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as target:
            target.writelines(blocks(source))
        return
    session, bucket = client(key)
    with session:
        session.post(f"{bucket}/{key}", content=blocks(source),
                     headers={"Content-Type": mime, "Content-Length": str(size)}).raise_for_status()


def download(kind, key, target):
    if kind == "local":
        with local_path(key).open("rb") as source:
            copy(blocks(source), target)
        return
    session, bucket = client(key)
    with session, session.stream("GET", f"{bucket}/{key}") as response:
        response.raise_for_status()
        copy(response.iter_bytes(BLOCK), target)


def copy(parts, target):
    size = 0
    for part in parts:
        size += len(part)
        if size > LIMIT:
            raise StorageError()
        target.write(part)


def remove(kind, key):
    if kind == "local":
        local_path(key).unlink(missing_ok=True)
        return
    session, bucket = client(key)
    with session:
        session.request("DELETE", bucket, json={"prefixes": [key]}).raise_for_status()
