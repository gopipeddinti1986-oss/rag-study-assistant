from secrets import token_urlsafe
from app.auth.hashing import hash_password, verify_password

password = token_urlsafe()
hashed = hash_password(password)
assert verify_password(password, hashed)
assert not verify_password(token_urlsafe(), hashed)
