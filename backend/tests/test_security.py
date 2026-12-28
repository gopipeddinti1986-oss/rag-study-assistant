from datetime import datetime, timedelta, timezone
from uuid import uuid4

import bcrypt
import pytest
from fastapi.testclient import TestClient
import jwt

from app.auth.limits import limits
from app.config import SECRET_KEY, UPLOAD_DIR
from app.database.database import transaction
from app.database.models import Document, ChatHistory, Conversation, Message
from app.main import app
from app.repositories.study import OwnedRepository, find_user
from app.services import recovery

PASS = "Fixture only study passphrase 49"


@pytest.fixture(autouse=True)
def client(migrated):
    limits.windows.clear()
    yield TestClient(app)
    limits.windows.clear()


def register(client):
    account = dict(name="Test Student", email=f"{uuid4()}@example.org", password=PASS)
    response = client.post("/auth/signup", json=account)
    assert response.status_code == 200 and PASS not in response.text
    return account


def login(client, account):
    response = client.post("/auth/login", data=dict(username=account["email"], password=account["password"]))
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_registration(client, db):
    account = register(client)
    assert client.post("/auth/signup", json=account).status_code == 400
    assert find_user(db, account["email"]).hashed_password.startswith("$argon2id$")
    for weak in ["short", "a" * 32, "password123456789"]:
        response = client.post("/auth/signup", json={**account, "password": weak})
        assert response.status_code == 422 and weak not in response.text
    assert client.post("/auth/login", data={"username":account["email"],"password":"bad"}).status_code == 401


def test_profile_and_logout(client):
    headers = login(client, register(client))
    profile = client.patch("/auth/me", headers=headers, json={"name":"New Name"})
    assert profile.json()["name"] == "New Name"
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_https_reset_delivery(monkeypatch):
    from app.services import recovery
    sent = []
    import httpx
    origin = recovery.CORS_ORIGINS[0]
    monkeypatch.setenv("RESET_ORIGIN", origin)
    monkeypatch.setenv("SMTP_FROM", "study@example.org")
    monkeypatch.setenv("RESEND_API_KEY", "fixture")
    def capture(self, request, **kwargs):
        sent.append(request)
        return httpx.Response(200, request=request, json={"id": "fixture"})
    monkeypatch.setattr(httpx.Client, "send", capture)
    recovery.send_link("reader@example.org", "synthetic")
    assert str(sent[0].url) == "https://api.resend.com/emails"
    assert sent[0].headers["authorization"] == "Bearer fixture"
    assert origin + "/reset-password#token=synthetic" in sent[0].content.decode()


def test_claims(client):
    headers = login(client, register(client))
    claims = jwt.decode(headers["Authorization"].split()[1], SECRET_KEY, algorithms=["HS256"],
                        audience="rag-study-web", issuer="rag-study-api")
    for key, value in [("exp", 1), ("iat", 9999999999), ("aud", "other"), ("iss", "other"),
                       ("type", "reset"), ("sub", "invalid"), ("ver", 44)]:
        token = jwt.encode({**claims, key:value}, SECRET_KEY, algorithm="HS256")
        assert client.get("/auth/me", headers={"Authorization":"Bearer " + token}).status_code == 401


@pytest.mark.parametrize("headers", [{}, {"Authorization":"Bearer invalid"}])
def test_protected(client, headers):
    for method, url in [("GET","/auth/me"), ("PATCH","/auth/me"), ("POST","/auth/logout"), ("GET","/documents"), ("GET","/history"),
                        ("POST","/upload"), ("DELETE","/documents/a.pdf"),
                        ("GET","/documents/a.pdf/file"), ("POST","/ask"), ("POST","/ask/stream")]:
        assert client.request(method, url, headers=headers).status_code == 401


def test_recovery(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr(recovery, "send_link", lambda email, token: sent.append(token))
    account = register(client)
    headers = login(client, account)
    for email in ("absent@example.org", account["email"]):
        response = client.post("/auth/forgot-password", json={"email":email})
        assert response.status_code == 202
    assert len(sent) == 1 and sent[0] not in response.text
    with transaction(db):
        user = find_user(db, account["email"])
        assert user.reset_digest != sent[0]
        user.reset_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    account["password"] += " changed"
    def reset():
        return client.post("/auth/reset-password", json=dict(token=sent[-1], password=account["password"]))
    assert reset().status_code == 400
    client.post("/auth/forgot-password", json={"email":account["email"]})
    assert reset().status_code == 200 and reset().status_code == 400
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert login(client, account)


def test_ownership(client, db):
    first = register(client)
    second = register(client)
    headers = login(client, second)
    with transaction(db):
        a = find_user(db, first["email"])
        b = find_user(db, second["email"])
        db.add(ChatHistory(user_email=a.email, question="Private", answer="Private"))
        db.add(Document(user_id=a.id, filename="private.pdf", object_key=f"{a.id}/private.pdf", page_count=1))
        thread = OwnedRepository(db, a).create(Conversation, title="Private")
        other = OwnedRepository(db, b)
        assert other.get(Conversation, thread.id) is None
        assert not other.delete(Conversation, thread.id)
        assert not other.list(Message)
    assert client.get("/history", headers=headers).json() == {"history": []}
    path = UPLOAD_DIR / str(a.id) / "private.pdf"
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(b"private")
    assert client.get("/documents/private.pdf/file", headers=headers).status_code == 404
    assert client.get("/documents/..%5Cprivate.pdf/file", headers=headers).status_code == 400
    assert client.get("/documents/private.pdf/file", headers=login(client, first)).content == b"private"


def test_limits_and_cors(client):
    for i in range(11):
        response = client.post("/auth/login", data=dict(username=str(i), password="bad"))
        assert response.status_code == (401 if i < 10 else 429)
    assert int(response.headers["Retry-After"]) > 0
    response = client.options("/auth/login", headers={"Origin":"https://invalid.example",
                                                       "Access-Control-Request-Method":"POST"})
    assert "access-control-allow-origin" not in response.headers


def test_legacy_login(client, db):
    account = register(client)
    with transaction(db):
        user = find_user(db, account["email"])
        user.hashed_password = bcrypt.hashpw(PASS.encode(), bcrypt.gensalt()).decode()
    login(client, account)
    db.refresh(user)
    assert user.hashed_password.startswith("$argon2id$")


def test_account_limits(client):
    account = register(client)
    for i in range(7):
        response = client.post("/auth/login", data={"username": account["email"], "password": "invalid"})
        assert response.status_code == (401 if i < 6 else 429)


def test_recovery_mail(monkeypatch):
    from unittest.mock import MagicMock
    from secrets import token_urlsafe
    origin = "https://study.example.org"
    monkeypatch.setattr(recovery, "CORS_ORIGINS", [origin])
    for key, value in dict(RESET_ORIGIN=origin, SMTP_HOST="mail.example.org",
                           SMTP_FROM="app@example.org", SMTP_USER="app",
                           SMTP_PASSWORD=token_urlsafe()).items():
        monkeypatch.setenv(key, value)
    smtp = MagicMock()
    monkeypatch.setattr(recovery.smtplib, "SMTP_SSL", smtp)
    token = token_urlsafe(32)
    recovery.send_link("student@example.org", token)
    message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    assert message["To"] == "student@example.org"
    assert origin + "/reset-password#token=" + token in message.get_content()
    monkeypatch.setenv("RESET_ORIGIN", "https://invalid.example")
    with pytest.raises(ValueError):
        recovery.send_link("student@example.org", token)
    smtp.assert_called_once()


def test_database_protection(db):
    from sqlalchemy import text
    if db.get_bind().dialect.name == "postgresql":
        rows = db.execute(text(
            "SELECT relname FROM pg_class WHERE relnamespace = current_schema()::regnamespace "
            "AND relname IN ('users','chat_history') AND relrowsecurity"
        ))
        assert set(rows.scalars()) == {"users", "chat_history"}
    else:
        assert db.scalar(text("PRAGMA foreign_keys")) == 1
