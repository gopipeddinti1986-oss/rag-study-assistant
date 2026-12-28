import hashlib
import logging
import os
import secrets
import smtplib
import ssl
import httpx
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from sqlalchemy import update

from app.config import CORS_ORIGINS
from app.database.database import SessionLocal, transaction
from app.database.models import User
from app.repositories.study import find_user


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def send_link(email, token):
    origin = os.environ["RESET_ORIGIN"]
    if origin not in CORS_ORIGINS:
        raise ValueError("Untrusted reset origin")
    message = EmailMessage()
    message["Subject"] = "Reset your Study Assistant password"
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = email
    message.set_content(f"Open this link within 15 minutes to reset your password. "
                        f"If you did not request it, ignore this email.\n\n"
                        f"{origin}/reset-password#token={token}")
    if key := os.getenv("RESEND_API_KEY"):
        with httpx.Client(timeout=10, trust_env=False, follow_redirects=False) as client:
            client.post("https://api.resend.com/emails",
                        headers={"Authorization": f"Bearer {key}"},
                        json={"from": message["From"], "to": [email],
                              "subject": message["Subject"], "text": message.get_content()}).raise_for_status()
        return
    with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "465")),
                          timeout=10, context=ssl.create_default_context()) as smtp:
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)


def request_reset(email):
    try:
        token = secrets.token_urlsafe(32)
        with SessionLocal() as db, transaction(db):
            user = find_user(db, email)
            if user is None:
                return
            recipient = user.email
            user.reset_digest = digest(token)
            user.reset_until = datetime.now(timezone.utc) + timedelta(minutes=15)
        send_link(recipient, token)
    except Exception:
        logging.getLogger(__name__).error("Password recovery delivery failed")


def consume_reset(db, token, hashed_password):
    with transaction(db):
        result = db.execute(update(User).where(
            User.reset_digest == digest(token), User.reset_until > datetime.now(timezone.utc)
        ).values(hashed_password=hashed_password, reset_digest=None, reset_until=None,
                 session_version=User.session_version + 1))
        return result.rowcount == 1
