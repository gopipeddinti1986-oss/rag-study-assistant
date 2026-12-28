"""Count local legacy candidates without reading contents or revealing names."""
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "uploads"
counts = Counter()
if root.is_dir() and not root.is_symlink():
    for path in root.rglob("*"):
        if path.is_symlink():
            counts["links excluded"] += 1
        elif path.is_file() and path.suffix.lower() in {".pdf", ".pptx", ".docx", ".txt"}:
            counts["nonempty" if path.stat().st_size else "empty"] += 1
print("Local originals only. Ownership unverified.", dict(counts))
