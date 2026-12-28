import os
from threading import Lock

import numpy as np

MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
REVISION = os.getenv("EMBEDDING_REVISION") or None
MODEL_ID = MODEL + ("@" + REVISION if REVISION else "")
RUNTIME = os.getenv("EMBEDDING_RUNTIME", "torch")
if RUNTIME == "onnx":
    MODEL_ID += ":onnx-quint8"
elif RUNTIME != "torch":
    raise RuntimeError("Invalid embedding runtime")
if os.getenv("VECTOR_BACKEND") == "pgvector":
    MODEL_ID += ":pgvector"
BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))
if not 1 <= BATCH_SIZE <= 128:
    raise ValueError("Invalid embedding batch size")
_lock = Lock()
_inference = Lock()
_model = None


def get_model():
    global _model
    with _lock:
        if _model is None:
            if RUNTIME == "onnx":
                from app.services.compact_model import MiniLM
                _model = MiniLM(MODEL, REVISION)
            else:
                from sentence_transformers import SentenceTransformer
                _model = SentenceTransformer(MODEL, revision=REVISION, trust_remote_code=False)
        return _model


def offsets(text):
    model = get_model()
    if RUNTIME == "onnx":
        return model.tokenizer.encode(text, add_special_tokens=False).offsets
    tokens = model.tokenizer(text, add_special_tokens=False, truncation=False,
                             return_offsets_mapping=True, verbose=False)
    return tokens["offset_mapping"]


def capacity():
    model = get_model()
    if RUNTIME == "onnx":
        return model.max_seq_length - model.tokenizer.num_special_tokens_to_add(False)
    return model.max_seq_length - model.tokenizer.num_special_tokens_to_add(pair=False)


def dimension(model):
    if hasattr(model, "get_embedding_dimension"):
        return model.get_embedding_dimension()
    return model.get_sentence_embedding_dimension()


def create_embeddings(chunks):
    model = get_model()
    with _inference:
        vectors = np.asarray(model.encode(chunks, batch_size=BATCH_SIZE, normalize_embeddings=True,
                                         show_progress_bar=False), dtype=np.float32)
    if (vectors.shape != (len(chunks), dimension(model))
            or not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)):
        raise ValueError("Embedding shape or normalization mismatch")
    return vectors
