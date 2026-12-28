from secrets import token_urlsafe
from threading import BoundedSemaphore

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(memory_cost=32768, time_cost=3, parallelism=1)
slots = BoundedSemaphore(2)


def hash_password(password):
    with slots:
        return hasher.hash(password)


def verify_password(password, hashed_password):
    with slots:
        try:
            if hashed_password.startswith("$2"):
                raw = password.encode()
                return len(raw) <= 72 and bcrypt.checkpw(raw, hashed_password.encode())
            return hasher.verify(hashed_password, password)
        except (InvalidHashError, VerificationError, ValueError):
            return False


DUMMY_HASH = hash_password(token_urlsafe(32))
