import os
import re
import unicodedata

from app.services import embeddings

SIZE = int(os.getenv("CHUNK_TOKENS", "220"))
OVERLAP = int(os.getenv("CHUNK_OVERLAP", "32"))
if not 0 <= OVERLAP < SIZE <= 2048:
    raise ValueError("Invalid chunk size or overlap")


def normalize(text):
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00ad", "").replace("\u200b", "").replace("\x00", "")
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[^\S\n]+", " ", text)).strip()


def boundary(text, offsets, end, minimum, separators=("\n\n", "\n", ". ", "? ", "! ", " ")):
    """Prefer a complete paragraph, then line, sentence, word or token."""
    if not separators:
        return end
    for i in range(end, minimum - 1, -1):
        gap = text[offsets[i - 1][1] - 1:offsets[i][0]]
        if separators[0] in gap:
            return i
    return boundary(text, offsets, end, minimum, separators[1:])


def split_text(text, chunk_size=SIZE, overlap=OVERLAP):
    text = normalize(text)
    if not text:
        return
    size = min(chunk_size, embeddings.capacity())
    if not 0 <= overlap < size:
        raise ValueError("Overlap must be smaller than the model token budget")
    # Tokenize bounded windows, retaining global offsets across window boundaries.
    # This avoids allocating millions of token objects for a single Office page.
    from itertools import islice
    stream = window_offsets(text)
    offsets = []
    while True:
        offsets.extend(islice(stream, size + 1 - len(offsets)))
        if not offsets:
            break
        end = min(size, len(offsets))
        if end < len(offsets):
            end = boundary(text, offsets, end, max(overlap + 1, size * 2 // 3))
        while end:
            chunk = text[offsets[0][0]:offsets[end - 1][1]].strip()
            if len(chunk) <= 16000 and len(embeddings.offsets(chunk)) <= size:
                break
            end -= 1
        if not end:
            raise ValueError("A token exceeds the supported chunk size")
        if chunk:
            yield chunk
        if end == len(offsets):
            break
        del offsets[:max(1, end - overlap)]


def window_offsets(text):
    base = 0
    while base < len(text):
        end = min(base + 32768, len(text))
        if end < len(text):
            gap = max(text.rfind(separator, base + 16384, end) for separator in (" ", "\n"))
            if gap >= 0:
                end = gap + 1
        for left, right in embeddings.offsets(text[base:end]):
            yield base + left, base + right
        base = end
