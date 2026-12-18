from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import _check_and_auth, get_current_user, SESSION_COOKIE
from ..models import User
from ..schemas import UserRegister, UserOut, TokenOut, LoginIn
from ..security import hash_password, create_access_token
from ..csrf import CSRF_COOKIE, new_token
from ..config import ACCESS_TOKEN_EXPIRE_MINUTES

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="username already exists")
    db.refresh(user)
    return user


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = _check_and_auth(db, payload.username, payload.password)
    return TokenOut(access_token=create_access_token(user.username))


@router.post("/session")
def create_session(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = _check_and_auth(db, payload.username, payload.password)
    token = create_access_token(user.username)
    csrf = new_token()
    max_age = ACCESS_TOKEN_EXPIRE_MINUTES * 60
    response.set_cookie(
        SESSION_COOKIE, token,
        httponly=True, samesite="lax", secure=False, max_age=max_age, path="/",
    )
    response.set_cookie(
        CSRF_COOKIE, csrf,
        httponly=False, samesite="lax", secure=False, max_age=max_age, path="/",
    )
    return {
        "user": {"id": user.id, "username": user.username, "role": user.role},
        "csrf_token": csrf,
    }


@router.delete("/session")
def delete_session(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@router.get("/csrf")
def get_csrf(request: Request):
    return {"csrf_token": request.cookies.get(CSRF_COOKIE) or ""}