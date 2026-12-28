import os
import threading
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User

TOKEN_LIFETIME = timedelta(days=7)

# OWASP's minimum Argon2id settings (19 MiB). The library default uses 64 MiB,
# too much for a 512 MB server. The semaphore caps memory under parallel logins.
hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
hashing_slots = threading.Semaphore(2)

router = APIRouter(prefix="/auth")
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def normalise(cls, value: str) -> str:
        return value.strip().lower()


class NewCredentials(Credentials):
    password: str = Field(min_length=8, max_length=128)


def session_for(user: User) -> dict:
    expires = datetime.now(timezone.utc) + TOKEN_LIFETIME
    token = jwt.encode(
        {"sub": str(user.id), "exp": expires}, os.environ["JWT_SECRET"], algorithm="HS256"
    )
    return {"token": token, "email": user.email}


@router.post("/signup", status_code=201)
def signup(body: NewCredentials, session: Session = Depends(get_session)):
    with hashing_slots:
        password_hash = hasher.hash(body.password)
    user = User(email=body.email, password_hash=password_hash)
    session.add(user)
    try:
        # The unique constraint decides, so two simultaneous sign-ups cannot both pass.
        session.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists.")
    return session_for(user)


@router.post("/login")
def login(body: Credentials, session: Session = Depends(get_session)):
    user = session.scalar(select(User).where(User.email == body.email))
    if user:
        try:
            with hashing_slots:
                hasher.verify(user.password_hash, body.password)
            return session_for(user)
        except VerifyMismatchError:
            pass
    raise HTTPException(401, "Wrong email or password.")


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> User:
    """Dependency for every protected endpoint."""
    if credentials:
        try:
            claims = jwt.decode(
                credentials.credentials,
                os.environ["JWT_SECRET"],
                algorithms=["HS256"],
                options={"require": ["exp", "sub"]},
            )
            user = session.get(User, int(claims["sub"]))
            if user:
                return user
        except (jwt.InvalidTokenError, ValueError):
            pass
    raise HTTPException(401, "Please log in.")


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email}
