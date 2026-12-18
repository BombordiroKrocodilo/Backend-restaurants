from fastapi import Depends, HTTPException, Request
from fastapi.security import (
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import verify_password, decode_access_token
from .ratelimit import is_locked, register_failure, reset

basic_scheme = HTTPBasic(auto_error=False)
basic_required = HTTPBasic(auto_error=True)
bearer_scheme = HTTPBearer(auto_error=False)

SESSION_COOKIE = "session"


def _get_user_by_username(db: Session, username: str) -> User | None:
    return db.query(User).filter(User.username == username).first()


def _authenticate(db: Session, username: str, password: str) -> User | None:
    user = _get_user_by_username(db, username)
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def _check_and_auth(db: Session, username: str, password: str) -> User:
    key = f"login:{username}"
    if is_locked(key):
        raise HTTPException(status_code=429, detail="too many attempts")

    user = _authenticate(db, username, password)
    if user is None:
        register_failure(key)
        raise HTTPException(
            status_code=401,
            detail="invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

    reset(key)
    return user


def get_current_user_optional(
    request: Request,
    basic: HTTPBasicCredentials | None = Depends(basic_scheme),
    bearer: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if bearer is not None:
        username = decode_access_token(bearer.credentials)
        if not username:
            raise HTTPException(status_code=401, detail="invalid token")
        user = _get_user_by_username(db, username)
        if user is None:
            raise HTTPException(status_code=401, detail="invalid token")
        return user

    token = request.cookies.get(SESSION_COOKIE)
    if token:
        username = decode_access_token(token)
        if username:
            user = _get_user_by_username(db, username)
            if user is not None:
                return user

    if basic is not None:
        return _check_and_auth(db, basic.username, basic.password)

    return None


def get_current_user(
    user: User | None = Depends(get_current_user_optional),
) -> User:
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="authentication required",
            headers={"WWW-Authenticate": 'Basic realm="api"'},
        )
    return user


def require_owner_or_admin(owner_id: int, user: User) -> None:
    if user.role == "admin":
        return
    if owner_id != user.id:
        raise HTTPException(status_code=403, detail="forbidden")