from fastapi import BackgroundTasks, Response
from sqlalchemy import update
from app.auth.hashing import DUMMY_HASH
from app.auth.limits import limits
from app.services.recovery import request_reset, consume_reset
from app.schemas.user import ProfileUpdate, RecoveryRequest, PasswordReset
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.database import get_db, transaction
from app.repositories.study import find_user
from app.database.models import User
from app.schemas.user import UserCreate
from app.auth.hashing import hash_password, verify_password
from app.auth.jwt import create_access_token, get_current_user

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.get("/me")
def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
    }


@router.post("/signup")
def signup(
    user: UserCreate,
    db: Session = Depends(get_db)
):
    existing_user = find_user(db, user.email)

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered."
        )

    new_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hash_password(user.password)
    )

    try:
        with transaction(db):
            db.add(new_user)
    except IntegrityError as exc:
        if not find_user(db, user.email):
            raise
        raise HTTPException(
            status_code=400,
            detail="Email already registered.",
        ) from exc


    return {
        "message": "User registered successfully.",
        "user": {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email
        }
    }


@router.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    email = form_data.username.strip()
    limits.check("login", email.casefold()[:320], 6)
    user = find_user(db, email)
    stored = user.hashed_password if user else DUMMY_HASH
    if len(form_data.password) > 128 or not verify_password(form_data.password, stored) or not user:
        raise HTTPException(401, "Invalid email or password.")
    if stored.startswith("$2"):
        with transaction(db):
            changed = db.execute(update(User).where(
                User.id == user.id, User.hashed_password == stored
            ).values(hashed_password=hash_password(form_data.password)))
            if not changed.rowcount:
                raise HTTPException(401, "Sign in again.")
    return dict(access_token=create_access_token(user), token_type="bearer")


@router.patch("/me")
def update_profile(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with transaction(db):
        user.name = data.name
    return get_profile(user)


@router.post("/logout", status_code=204)
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with transaction(db):
        db.execute(update(User).where(User.id == user.id).values(session_version=User.session_version + 1))
    return Response(status_code=204)


@router.post("/forgot-password", status_code=202)
def forgot_password(data: RecoveryRequest, tasks: BackgroundTasks):
    limits.check("recovery", data.email.casefold(), 3, 900)
    tasks.add_task(request_reset, data.email)
    return {"message": "If this account exists, check your email for a reset link."}


@router.post("/reset-password")
def reset_password(data: PasswordReset, db: Session = Depends(get_db)):
    if not consume_reset(db, data.token, hash_password(data.password)):
        raise HTTPException(400, "Invalid or expired reset link.")
    return {"message": "Password changed. Sign in again."}
