from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import User
from app.schemas import Token, UserIn, UserOut
from app.security import DUMMY_HASH, CurrentUser, Db, create_token, hasher, require_admin

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db):
    user = db.scalar(select(User).where(User.email == form.username.strip().lower()))
    valid = hasher.verify(form.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401, "Wrong email or password", {"WWW-Authenticate": "Bearer"})
    return Token(access_token=create_token(user))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.post(
    "/users", response_model=UserOut, status_code=201, dependencies=[Depends(require_admin)]
)
def create_user(data: UserIn, db: Db):
    user = User(email=data.email, password_hash=hasher.hash(data.password), role=data.role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email already registered") from None
    return user
