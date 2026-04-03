from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..schemas import AuthLoginRequest, AuthLoginResponse, AuthUserOut
from ..security import create_token, get_current_user, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=AuthLoginResponse)
def login(payload: AuthLoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")

    return AuthLoginResponse(
        token=create_token(user),
        user=AuthUserOut(username=user.username, role=user.role),
    )


@router.get("/me", response_model=AuthUserOut)
def me(user: User = Depends(get_current_user)):
    return AuthUserOut(username=user.username, role=user.role)
