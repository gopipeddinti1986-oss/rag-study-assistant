from types import SimpleNamespace
from app.auth.jwt import create_access_token, verify_access_token

user = SimpleNamespace(id=1, email="fixture@example.org", session_version=0)
assert verify_access_token(create_access_token(user))["sub"] == "1"
