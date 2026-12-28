"""Local checks before serving production traffic. Never log values."""
import os
import shutil

from app.config import CORS_ORIGINS
from app.services import storage, vector_store


def verify_production():
    required = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "GROQ_API_KEY",
                "RESET_ORIGIN", "SMTP_FROM")
    if os.getenv("RESEND_API_KEY"):
        required += ("RESEND_API_KEY",)
    else:
        required += ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD")
    if vector_store.BACKEND == "chroma":
        if os.getenv("RENDER"):
            raise RuntimeError("Render requires durable pgvector storage")
        required += ("CHROMA_DIR",)
    else:
        from app.database.database import engine
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT embedding <=> embedding FROM public.study_vectors LIMIT 0")
            if conn.exec_driver_sql("SELECT row_security_active('public.study_vectors')").scalar():
                raise RuntimeError("Vector access requires the backend table owner")
    missing = [name for name in required if not os.getenv(name, "").strip()
               or os.getenv(name, "").lower().startswith(("replace-with", "your-"))]
    if missing:
        raise RuntimeError("Missing production settings " + ", ".join(missing))
    if os.environ["RESET_ORIGIN"] not in CORS_ORIGINS:
        raise RuntimeError("Untrusted RESET_ORIGIN")
    if storage.backend() != "supabase":
        raise RuntimeError("Private storage required")
    client, _ = storage.client("1/" + "0" * 32 + ".pdf")
    client.close()
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract required for production OCR")
