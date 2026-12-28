"""Exercise insertion and metadata filters on a temporary Chroma store."""
import pytest

if __name__ == "__main__":
    raise SystemExit(pytest.main(["tests/test_rag.py", "-k", "chroma_authorization"]))
