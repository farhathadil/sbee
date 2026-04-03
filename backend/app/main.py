from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .api.admin import router as admin_router
from .api.auth import router as auth_router
from .api.quiz import router as quiz_router
from .db import Base, SessionLocal, engine
from .models import Word
from .security import seed_default_users
from .services.parser import parse_csv

os.makedirs("data", exist_ok=True)
Base.metadata.create_all(bind=engine)


def normalize_word(value: str) -> str:
    return " ".join(value.strip().lower().split())


def seed_default_csv() -> None:
    default_seed_path = os.getenv("DEFAULT_SEED_CSV", "/app/seed/Spelling_Bee_2026_Grade7_8.csv")
    if not os.path.exists(default_seed_path):
        return

    db = SessionLocal()
    try:
        has_words = db.scalar(select(Word.id).limit(1))
        if has_words:
            return

        with open(default_seed_path, "rb") as handle:
            rows, _ = parse_csv(handle.read())

        for row in rows:
            if not row.word or not row.meaning:
                continue

            db.add(
                Word(
                    word=row.word.strip(),
                    normalized_word=normalize_word(row.word),
                    meaning=row.meaning.strip(),
                    difficulty="medium",
                    source_doc=os.path.basename(default_seed_path),
                    is_active=True,
                )
            )

        db.commit()
    finally:
        db.close()


def seed_accounts() -> None:
    db = SessionLocal()
    try:
        seed_default_users(db)
    finally:
        db.close()


seed_accounts()
seed_default_csv()

app = FastAPI(title="Spelling Bee Practice API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"ok": True}


app.include_router(admin_router)
app.include_router(auth_router)
app.include_router(quiz_router)
