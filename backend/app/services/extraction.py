"""Bounded validation and page-wise extraction. No Office links are followed."""
import codecs
import hashlib
import os
import posixpath
import re
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile, BadZipFile

import pymupdf
from defusedxml.ElementTree import fromstring
from fastapi import HTTPException

from app.services import storage

OFFICE = "application/vnd.openxmlformats-officedocument."
MIME = {".pdf": "application/pdf", ".txt": "text/plain",
        ".docx": OFFICE + "wordprocessingml.document",
        ".pptx": OFFICE + "presentationml.presentation"}
MAX_PAGES = 1000
MAX_TEXT = 4_000_000


class InvalidDocument(ValueError):
    """Safe message for the document owner."""


def check_name(name):
    if (Path(name).suffix.lower() not in MIME or len(name.encode()) > 255
            or re.search(r'[/\\:\x00-\x1f]', name) or name != name.strip()
            or (os.path.isreserved(name) if hasattr(os.path, "isreserved") else Path(name).is_reserved())):
        raise HTTPException(400, "Choose a valid PDF, DOCX, PPTX or TXT filename.")
    return Path(name).suffix.lower()


def validate(upload):
    suffix = check_name(upload.filename or "")
    if (upload.content_type or "").split(";")[0].strip().lower() != MIME[suffix]:
        raise HTTPException(415, "The MIME type does not match the filename.")
    source = upload.file
    digest = hashlib.sha256()
    size = 0
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    visible = False
    try:
        for block in storage.blocks(source):
            if not size:
                signature = b"%PDF-" if suffix == ".pdf" else b"PK\x03\x04"
                if suffix != ".txt" and not block.startswith(signature):
                    raise HTTPException(400, "File signature does not match the document type.")
            size += len(block)
            if size > storage.LIMIT:
                raise HTTPException(413, "Documents must be 25 MB or smaller.")
            digest.update(block)
            if suffix == ".txt":
                text = decoder.decode(block)
                if re.search(r"[\x00-\x08\x0e-\x1f]", text) or (size == len(block) and block.startswith(b"%PDF-")):
                    raise HTTPException(400, "Use a UTF-8 text file.")
                visible |= bool(text.strip())
        if suffix == ".txt":
            decoder.decode(b"", final=True)
            if not visible:
                raise HTTPException(422, "No readable text found.")
        if not size:
            raise HTTPException(422, "The document is empty.")
        if suffix in {".docx", ".pptx"}:
            with ZipFile(source) as archive:
                check_office(archive, suffix)
    except (UnicodeError, BadZipFile, InvalidDocument, KeyError, RuntimeError) as exc:
        raise HTTPException(400, "Invalid or damaged document.") from exc
    finally:
        source.seek(0)
    return suffix, digest.hexdigest(), size


def xml(archive, name):
    if archive.getinfo(name).file_size > 8_000_000:
        raise InvalidDocument("Office XML part exceeds the supported limit.")
    try:
        return fromstring(archive.read(name), forbid_dtd=True)
    except Exception as exc:
        raise InvalidDocument("Unreadable Office XML.") from exc


def check_office(archive, suffix):
    items = archive.infolist()
    if (len(items) > 4000 or sum(i.file_size for i in items) > 100_000_000
            or len(set(archive.namelist())) != len(items)
            or any(i.flag_bits & 1 or i.filename.lower().endswith("vbaproject.bin") for i in items)):
        raise InvalidDocument("Unsupported or oversized Office archive.")
    main = "word/document.xml" if suffix == ".docx" else "ppt/presentation.xml"
    archive.getinfo(main)
    types = xml(archive, "[Content_Types].xml")
    if not any(e.get("PartName") == "/" + main and e.get("ContentType") == MIME[suffix] + ".main+xml"
               for e in types):
        raise InvalidDocument("Incorrect Office document type.")


def tag(node):
    return node.tag.rsplit("}", 1)[-1]


def office_pages(path, suffix):
    with ZipFile(path) as archive:
        check_office(archive, suffix)
        if suffix == ".docx":
            parts = []
            for e in xml(archive, "word/document.xml").iter():
                if tag(e) == "t":
                    parts.append(e.text or "")
                elif tag(e) == "p":
                    parts.append("\n")
                elif tag(e) == "lastRenderedPageBreak" or (
                        tag(e) == "br" and "page" in e.attrib.values()):
                    yield "".join(parts)
                    parts = []
            yield "".join(parts)
        else:
            rels = xml(archive, "ppt/_rels/presentation.xml.rels")
            targets = {e.get("Id"): e.get("Target") for e in rels if e.get("TargetMode") != "External"}
            for slide in xml(archive, "ppt/presentation.xml").iter():
                if tag(slide) != "sldId":
                    continue
                rid = next((v for k, v in slide.attrib.items() if k.endswith("}id")), None)
                name = posixpath.normpath(posixpath.join("ppt", targets[rid])).lstrip("/")
                if not re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
                    raise InvalidDocument("Invalid slide reference.")
                yield " ".join(e.text or "" for e in xml(archive, name).iter() if tag(e) == "t")


def ocr(page):
    executable = shutil.which("tesseract")
    if not executable:
        raise InvalidDocument("OCR unavailable. Install Tesseract and retry.")
    scale = min(2.5, 3000 / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY)
    try:
        result = subprocess.run(
            [executable, "stdin", "stdout", "-l", os.getenv("OCR_LANGUAGE", "eng")],
            input=pix.tobytes("png"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=45, check=True)
        return result.stdout.decode("utf-8")
    except (OSError, subprocess.SubprocessError) as exc:
        raise InvalidDocument("OCR unavailable or timed out. Retry after checking Tesseract.") from exc


def raw_pages(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with pymupdf.open(path) as doc:
            if doc.needs_pass or len(doc) > MAX_PAGES or doc.is_repaired:
                raise InvalidDocument("Use an undamaged, unlocked PDF with up to 1000 pages.")
            for page in doc:
                text = page.get_text()
                if not text.strip() and page.get_image_info():
                    text = ocr(page)
                yield text
    elif suffix == ".txt":
        with path.open(encoding="utf-8-sig") as source:
            while part := source.read(4000):
                yield part
    else:
        yield from office_pages(path, suffix)


def pages(path):
    total = 0
    for number, text in enumerate(raw_pages(path), 1):
        total += len(text)
        if total > MAX_TEXT or number > MAX_PAGES:
            raise InvalidDocument("Document exceeds 1000 pages or 4 million characters.")
        yield number, text.strip()
