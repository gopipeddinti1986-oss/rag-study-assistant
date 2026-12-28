"""Rehearse a verified legacy SQLite copy against an isolated local PostgreSQL clone.

Always roll back. Never execute against production. The returned ID maps must remain private.
"""
from datetime import datetime, timezone

from sqlalchemy import insert, select

from app.database.models import User, ChatHistory


class ReconciliationRequired(Exception):
    pass


def timestamp(value):
    if not value:
        raise ReconciliationRequired("Missing source timestamp")
    value = datetime.fromisoformat(value)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def remap(source_ids, taken):
    next_id = max(taken.union(source_ids), default=0)
    mapping = {}
    for original in sorted(source_ids):
        if original in taken:
            next_id += 1
            mapping[original] = next_id
        else:
            mapping[original] = original
    if next_id > 2147483647 or any(key <= 0 for key in mapping):
        raise ReconciliationRequired("Review identifier range")
    return mapping


def rehearse(source, engine):
    if (engine.url.host not in {"127.0.0.1", "::1", "localhost"}
            or not engine.url.database.startswith("rag_test_") or engine.url.query
            or engine.dialect.name != "postgresql"):
        raise RuntimeError("Requires a local disposable PostgreSQL clone")
    if source.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or source.execute(
            "PRAGMA foreign_key_check").fetchone():
        raise ReconciliationRequired("SQLite integrity failure")
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            previous = set(conn.scalars(select(User.id)))
            old_history = set(conn.scalars(select(ChatHistory.id)))
            users = remap({r[0] for r in source.execute("SELECT id FROM users")}, previous)
            history = remap({r[0] for r in source.execute("SELECT id FROM chat_history")}, old_history)
            seen = {email.strip().casefold() for email in conn.scalars(select(User.email))}
            owners = set()
            for uid, name, email, digest, created in source.execute(
                    "SELECT id,name,email,hashed_password,created_at FROM users"):
                canonical = email.strip().casefold()
                if not canonical or canonical in seen:
                    raise ReconciliationRequired("Identity collision requires owner review")
                if not digest.startswith(("$2a$", "$2b$", "$2y$", "$argon2id$")):
                    raise ReconciliationRequired("Review unsupported password format")
                seen.add(canonical)
                owners.add(email)
                conn.execute(insert(User).values(id=users[uid], name=name, email=email,
                                                 hashed_password=digest, created_at=timestamp(created)))
            for hid, email, question, answer, created in source.execute(
                    "SELECT id,user_email,question,answer,created_at FROM chat_history"):
                if email not in owners:
                    raise ReconciliationRequired("Unresolved history owner")
                conn.execute(insert(ChatHistory).values(id=history[hid], user_email=email,
                                                        question=question, answer=answer,
                                                        created_at=timestamp(created)))
            if (set(conn.scalars(select(User.id))) != previous.union(users.values())
                    or set(conn.scalars(select(ChatHistory.id))) != old_history.union(history.values())):
                raise ReconciliationRequired("Identifier reconciliation failed")
            return users, history
        finally:
            tx.rollback()
