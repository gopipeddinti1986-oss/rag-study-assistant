"""Local Playwright server. Launch via python -m from backend using runpy."""
import json
import os
from pathlib import Path
from tempfile import mkdtemp
from time import perf_counter
from secrets import token_urlsafe


def main():
    if os.getenv("STUDY_HOSTED_QA") == "1" and os.getenv("QA_STORAGE_TOKEN"):
        raise RuntimeError("Choose one isolated storage target")
    os.environ.pop("RENDER", None)
    root = Path(mkdtemp(prefix="study_release_"))
    native = os.getenv("VECTOR_BACKEND") == "pgvector"
    url = os.environ["TEST_DATABASE_URL"] if native else "sqlite:///" + (root / "qa.db").as_posix()
    os.environ.update(APP_ENV="test", TEST_DATABASE_URL=url,
                      SECRET_KEY=token_urlsafe(48), PYTHON_DOTENV_DISABLED="1", GROQ_API_KEY="",
                      DOCUMENT_STORAGE="local", UPLOAD_DIR=str(root / "uploads"), CHROMA_DIR=str(root / "chroma"),
                      CORS_ORIGINS="http://127.0.0.1:5194", HF_HUB_OFFLINE="1", OMP_NUM_THREADS="2",
                      ANONYMIZED_TELEMETRY="False", SMTP_HOST="")
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import event
    import uvicorn
    from app.database.database import engine
    from app.services import llm, embeddings
    from app.api import routes
    from app.main import app

    # Capture only synthetic mail, outside the repository and without a test API.
    os.environ.pop("RESEND_API_KEY", None)
    if folder := os.getenv("STUDY_TEST_OUTBOX"):
        from email.message import EmailMessage
        from unittest.mock import MagicMock
        from app.services import recovery
        os.environ.update(RESET_ORIGIN="http://127.0.0.1:5194", SMTP_FROM="qa@example.org",
                          SMTP_USER="qa", SMTP_PASSWORD=token_urlsafe())
        def capture(message: EmailMessage):
            if not str(message["To"]).endswith("@example.org"):
                raise ValueError("Only synthetic mail is allowed")
            path = Path(folder) / "reset.txt"
            with path.open("x", encoding="utf-8") as outbox:
                outbox.write(message.get_content().strip().splitlines()[-1])
        smtp = MagicMock()
        smtp.return_value.__enter__.return_value.send_message.side_effect = capture
        recovery.smtplib.SMTP_SSL = smtp

    # Optional disposable self-hosted Storage API with no upstream gateway.
    if os.getenv("QA_STORAGE_TOKEN"):
        import httpx
        from uuid import uuid4
        from app.services import storage
        base = "http://127.0.0.1:55382"
        bucket = "rag-qa-" + uuid4().hex
        headers = {"Authorization": "Bearer " + os.environ.pop("QA_STORAGE_TOKEN")}
        with httpx.Client(base_url=base, headers=headers, trust_env=False) as api:
            api.post("/bucket", json={"name": bucket, "id": bucket, "public": False}).raise_for_status()
            assert api.get("/bucket/" + bucket).raise_for_status().json()["public"] is False
        os.environ["DOCUMENT_STORAGE"] = "supabase"
        def isolated_storage(key):
            return httpx.Client(base_url=base + "/object/", headers=headers, trust_env=False), bucket
        storage.client = isolated_storage

    from sqlalchemy import inspect
    if inspect(engine).get_table_names():
        raise RuntimeError("Browser test requires an empty test database")
    command.upgrade(Config("alembic.ini"), "head")
    if native:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            with conn.connection.cursor() as cursor:
                cursor.execute(Path("ops/pgvector.sql").read_text())
    import psutil
    process = psutil.Process()

    @app.middleware("http")
    async def measure_memory(request, call_next):
        response = await call_next(request)
        mem = process.memory_info()
        print(f"API RSS {mem.rss/2**20:.1f} MiB peak {getattr(mem,'peak_wset',mem.rss)/2**20:.1f} MiB",
              flush=True)
        return response
    quote = "The SI unit of energy is the joule."
    ref = dict(source="S1", quote=quote)

    def answer(messages):
        assert quote in json.loads(messages[1]["content"])["passages"]["S1"]
        yield json.dumps(dict(ref, answer=quote))

    def material(messages):
        task = json.loads(messages[1]["content"])
        assert quote in task["passages"]["S1"]
        if task["task"].startswith("Write a quiz"):
            row = dict(format="true_false", question="Is energy measured in joules?",
                       options=["True", "False"], answer="True", explanation=quote)
        elif task["task"].startswith("Create distinct"):
            row = dict(front="What is the SI unit of energy?", back="Joule")
        else:
            row = dict(heading="Measurement", subheading="Energy units", text=quote,
                       concept="Joule", definition=quote, revision="Remember the unit of energy.")
        return json.dumps(dict(items=[dict(ref, **row)]))

    if os.getenv("STUDY_HOSTED_QA") == "1":
        import re
        import logging
        from dotenv import dotenv_values
        from app.services import storage
        logging.getLogger("httpx").setLevel(logging.WARNING)
        settings = dotenv_values(Path.home() / ".rag-study-qa.env", encoding="utf-8-sig", interpolate=False)
        url = (settings.get("SUPABASE_URL") or "").rstrip("/")
        if (not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url)
                or url in {"https://eouiezafyxwygghyvszi.supabase.co",
                           "https://fzmavtszodjkficblxwo.supabase.co"}
                or settings.get("SUPABASE_STORAGE_BUCKET") != "rag-qa-documents"
                or not settings.get("GROQ_API_KEY")
                or not settings.get("SUPABASE_SERVICE_ROLE_KEY")):
            raise RuntimeError("Isolated provider configuration required")
        for key in ("GROQ_API_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_STORAGE_BUCKET"):
            os.environ[key] = settings[key]
        os.environ.update(DOCUMENT_STORAGE="supabase", SUPABASE_URL=url,
                          GROQ_BASE_URL="https://api.groq.com", GROQ_MODEL=llm.DEFAULT_MODEL)
        probe, bucket = storage.client("1/" + "0"*32 + ".txt")
        with probe:
            response = probe.get(url + "/storage/v1/bucket/" + bucket)
            if (response.status_code != 200 or response.json().get("public") is not False
                    or response.json().get("id") != bucket):
                raise RuntimeError("Private QA bucket required")
    else:
        routes.stream_llm = answer
        llm.structured = material

    def timed(fn, name):
        def measure(*args, **kwargs):
            start = perf_counter()
            result = fn(*args, **kwargs)
            print(f"{name} {(perf_counter()-start)*1000:.2f} ms", flush=True)
            return result
        return measure

    embeddings.create_embeddings = timed(embeddings.create_embeddings, "Embedding batch")
    routes.retrieve = timed(routes.retrieve, "Retrieval")
    timed(embeddings.get_model, "Model load")()

    @event.listens_for(engine, "before_cursor_execute")
    def before(conn, cursor, statement, parameters, context, many):
        context.qa_start = perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def after(conn, cursor, statement, parameters, context, many):
        if "quiz_attempts" in statement and "avg(" in statement:
            print(f"Quiz aggregate execute {(perf_counter()-context.qa_start)*1000:.3f} ms", flush=True)

    uvicorn.run(app, host="127.0.0.1", port=8194, access_log=False)


if __name__ == "__main__":
    main()
