from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from typing import Literal

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import User

Role = Literal["admin", "student"]


@dataclass(frozen=True)
class AccountSeed:
    username: str
    password: str
    role: Role


def _secret_key() -> str:
    return os.getenv("AUTH_SECRET_KEY", "change-me-for-production")


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("utf-8").rstrip("=")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(f"{value}{padding}")


def hash_password(password: str, salt: str | None = None) -> str:
    effective_salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), effective_salt.encode("utf-8"), 390000)
    return f"{effective_salt}${derived.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        salt, expected = password_hash.split("$", maxsplit=1)
    except ValueError:
        return False
    current = hash_password(password, salt).split("$", maxsplit=1)[1]
    return hmac.compare_digest(current, expected)


def create_token(user: User) -> str:
    payload = {"sub": user.username, "role": user.role}
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(_secret_key().encode("utf-8"), payload_bytes, hashlib.sha256).digest()
    return f"{_b64encode(payload_bytes)}.{_b64encode(signature)}"


def decode_token(token: str) -> dict[str, str]:
    try:
        payload_part, signature_part = token.split(".", maxsplit=1)
        payload_bytes = _b64decode(payload_part)
        provided_sig = _b64decode(signature_part)
    except (ValueError, json.JSONDecodeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    expected_sig = hmac.new(_secret_key().encode("utf-8"), payload_bytes, hashlib.sha256).digest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token") from exc

    username = payload.get("sub")
    role = payload.get("role")
    if not username or role not in {"admin", "student"}:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")
    return {"username": username, "role": role}


def get_bearer_token(authorization: str | None = Header(default=None)) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return token


def get_current_user(token: str = Depends(get_bearer_token), db: Session = Depends(get_db)) -> User:
    payload = decode_token(token)
    user = db.scalar(select(User).where(User.username == payload["username"], User.is_active.is_(True)))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


def require_student_or_admin(user: User = Depends(get_current_user)) -> User:
    return user


def default_account_seeds() -> list[AccountSeed]:
    return [
        AccountSeed(username="admin", password=os.getenv("ADMIN_PASSWORD", "fdlSBE123#"), role="admin"),
        AccountSeed(username="user1", password=os.getenv("USER1_PASSWORD", "user123"), role="student"),
        AccountSeed(username="user2", password=os.getenv("USER2_PASSWORD", "user123"), role="student"),
    ]


def seed_default_users(db: Session) -> None:
    for account in default_account_seeds():
        existing = db.scalar(select(User).where(User.username == account.username))
        if existing:
            continue
        db.add(
            User(
                username=account.username,
                password_hash=hash_password(account.password),
                role=account.role,
                is_active=True,
            )
        )
    db.commit()
