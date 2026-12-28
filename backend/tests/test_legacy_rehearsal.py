import sqlite3
from contextlib import closing
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.auth.hashing import hash_password
from app.database.models import User, ChatHistory
from ops.legacy_rehearsal import remap, rehearse, ReconciliationRequired


def test_id_collision_reconciliation():
    assert remap({1, 2, 4}, {1, 3}) == {1: 5, 2: 2, 4: 4}


def test_disposable_import_rollback(db, tmp_path):
    engine = db.get_bind()
    with closing(sqlite3.connect(":memory:")) as source, closing(sqlite3.connect(tmp_path / "copy.db")) as backup:
        source.executescript("""
          CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE,
                             hashed_password TEXT, created_at TEXT);
          CREATE TABLE chat_history(id INTEGER PRIMARY KEY, user_email TEXT REFERENCES users(email),
                                    question TEXT, answer TEXT, created_at TEXT);
        """)
        email = f"{uuid4()}@example.org"
        hashed = hash_password(str(uuid4()))
        source.execute("INSERT INTO users VALUES(1,'Fixture',?,?,CURRENT_TIMESTAMP)", (email, hashed))
        source.execute("INSERT INTO chat_history VALUES(1,?,'question','answer',CURRENT_TIMESTAMP)", (email,))
        source.commit()
        source.backup(backup)
        if engine.dialect.name != "postgresql":
            with pytest.raises(RuntimeError):
                rehearse(backup, engine)
            return
        users = set(db.scalars(select(User.id)))
        history = set(db.scalars(select(ChatHistory.id)))
        ids, chats = rehearse(backup, engine)
        assert len(ids) == len(chats) == 1
        assert ids[1] not in users and chats[1] not in history
        backup.execute("INSERT INTO users VALUES(2,'Fixture',?,?,CURRENT_TIMESTAMP)", (email.upper(), hashed))
        with pytest.raises(ReconciliationRequired, match="collision"):
            rehearse(backup, engine)
        assert set(db.scalars(select(User.id))) == users
        assert set(db.scalars(select(ChatHistory.id))) == history
