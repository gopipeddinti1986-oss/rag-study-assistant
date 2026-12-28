import time
from uuid import uuid4

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, SECRET_KEY
from app.database.database import get_db
from app.database.models import User

ISSUER = "rag-study-api"
AUDIENCE = "rag-study-web"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def create_access_token(user):
    now = int(time.time())
    return jwt.encode({
        "sub": str(user.id), "email": user.email, "ver": user.session_version, "type": "access",
        "iss": ISSUER, "aud": AUDIENCE, "jti": uuid4().hex,
        "iat": now, "exp": now + ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }, SECRET_KEY, algorithm="HS256")


def verify_access_token(token):
    try:
        claims = jwt.decode(token, SECRET_KEY, algorithms=["HS256"], issuer=ISSUER,
                            audience=AUDIENCE, options={"require": ["exp", "iat", "sub", "aud", "iss", "jti"]})
        now = int(time.time())
        if (claims.get("type") != "access" or not claims["jti"]
                or not claims["sub"].isascii() or not claims["sub"].isdigit()
                or not 0 < int(claims["sub"]) <= 2147483647
                or any(type(claims.get(k)) is not int for k in ("iat", "exp", "ver"))
                or not claims["iat"] <= now < claims["exp"]
                or claims["exp"] - claims["iat"] > ACCESS_TOKEN_EXPIRE_MINUTES * 60):
            return None
        return claims
    except (jwt.PyJWTError, KeyError, ValueError, TypeError, OverflowError):
        return None


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    claims = verify_access_token(token)
    user = db.get(User, int(claims["sub"])) if claims else None
    if user is None or user.email != claims.get("email") or user.session_version != claims["ver"]:
        raise HTTPException(401, "Invalid or expired session.", headers={"WWW-Authenticate": "Bearer"})
    return user
