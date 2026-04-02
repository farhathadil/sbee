from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ImportBatch, ImportItem, QuizAttempt, Word
from ..schemas import ImportItemUpdate, WordCreate, WordOut, WordUpdate
from ..services.parser import parse_pdf

router = APIRouter(prefix="/api/admin", tags=["admin"])


def normalize_word(value: str) -> str:
    return " ".join(value.strip().lower().split())


@router.post("/imports/upload")
async def upload_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    payload = await file.read()
    parsed_lines, page_count = parse_pdf(payload)

    batch = ImportBatch(filename=file.filename, page_count=page_count, line_count=len(parsed_lines))
    db.add(batch)
    db.flush()

    for item in parsed_lines:
        status = "approved" if item.confidence >= 0.8 and item.word and item.meaning else "pending"
        db.add(
            ImportItem(
                batch_id=batch.id,
                line_no=item.line_no,
                raw_line=item.raw_line,
                parsed_word=item.word,
                parsed_meaning=item.meaning,
                confidence=item.confidence,
                status=status,
            )
        )

    db.commit()

    pending_count = db.scalar(select(func.count()).select_from(ImportItem).where(ImportItem.batch_id == batch.id, ImportItem.status == "pending"))
    approved_count = db.scalar(select(func.count()).select_from(ImportItem).where(ImportItem.batch_id == batch.id, ImportItem.status == "approved"))

    return {
        "batch_id": batch.id,
        "filename": file.filename,
        "page_count": page_count,
        "line_count": len(parsed_lines),
        "pending_count": pending_count,
        "approved_count": approved_count,
    }


@router.get("/imports")
def list_imports(db: Session = Depends(get_db)):
    batches = db.scalars(select(ImportBatch).order_by(ImportBatch.uploaded_at.desc())).all()
    return [
        {
            "id": b.id,
            "filename": b.filename,
            "uploaded_at": b.uploaded_at,
            "line_count": b.line_count,
            "page_count": b.page_count,
        }
        for b in batches
    ]


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    total_words = db.scalar(select(func.count()).select_from(Word)) or 0
    total_import_batches = db.scalar(select(func.count()).select_from(ImportBatch)) or 0
    pending_items = db.scalar(select(func.count()).select_from(ImportItem).where(ImportItem.status == "pending")) or 0
    total_attempts = db.scalar(select(func.count()).select_from(QuizAttempt)) or 0
    avg_score = db.scalar(select(func.avg(QuizAttempt.score_percent))) or 0

    return {
        "total_words": total_words,
        "total_import_batches": total_import_batches,
        "pending_items": pending_items,
        "total_attempts": total_attempts,
        "average_score": round(float(avg_score), 2),
    }


@router.get("/imports/{batch_id}/items")
def get_import_items(batch_id: int, status: str | None = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(ImportItem).where(ImportItem.batch_id == batch_id).order_by(ImportItem.line_no.asc())
    if status:
        stmt = stmt.where(ImportItem.status == status)
    items = db.scalars(stmt).all()
    return [
        {
            "id": i.id,
            "line_no": i.line_no,
            "raw_line": i.raw_line,
            "parsed_word": i.parsed_word,
            "parsed_meaning": i.parsed_meaning,
            "confidence": i.confidence,
            "status": i.status,
        }
        for i in items
    ]


@router.put("/import-items/{item_id}")
def update_import_item(item_id: int, payload: ImportItemUpdate, db: Session = Depends(get_db)):
    item = db.get(ImportItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Import item not found")

    item.parsed_word = payload.parsed_word
    item.parsed_meaning = payload.parsed_meaning
    item.status = payload.status
    db.commit()
    return {"ok": True}


@router.post("/imports/{batch_id}/commit")
def commit_import(batch_id: int, db: Session = Depends(get_db)):
    items = db.scalars(
        select(ImportItem).where(
            ImportItem.batch_id == batch_id,
            ImportItem.status == "approved",
            ImportItem.parsed_word.is_not(None),
            ImportItem.parsed_meaning.is_not(None),
        )
    ).all()

    upserts = 0
    for item in items:
        normalized = normalize_word(item.parsed_word or "")
        if not normalized:
            continue
        existing = db.scalar(select(Word).where(Word.normalized_word == normalized))
        if existing:
            existing.word = (item.parsed_word or "").strip()
            existing.meaning = (item.parsed_meaning or "").strip()
            existing.source_doc = f"batch:{batch_id}"
            upserts += 1
            continue

        db.add(
            Word(
                word=(item.parsed_word or "").strip(),
                normalized_word=normalized,
                meaning=(item.parsed_meaning or "").strip(),
                difficulty="medium",
                source_doc=f"batch:{batch_id}",
                is_active=True,
            )
        )
        upserts += 1

    db.commit()
    return {"imported": upserts}


@router.get("/words", response_model=list[WordOut])
def list_words(search: str | None = None, difficulty: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Word).order_by(Word.word.asc())
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where((Word.word.ilike(term)) | (Word.meaning.ilike(term)))
    if difficulty:
        stmt = stmt.where(Word.difficulty == difficulty)
    return list(db.scalars(stmt).all())


@router.post("/words", response_model=WordOut)
def create_word(payload: WordCreate, db: Session = Depends(get_db)):
    normalized = normalize_word(payload.word)
    if db.scalar(select(Word).where(Word.normalized_word == normalized)):
        raise HTTPException(status_code=409, detail="Word already exists")

    word = Word(
        word=payload.word.strip(),
        normalized_word=normalized,
        meaning=payload.meaning.strip(),
        difficulty=payload.difficulty,
        is_active=True,
    )
    db.add(word)
    db.commit()
    db.refresh(word)
    return word


@router.put("/words/{word_id}", response_model=WordOut)
def update_word(word_id: int, payload: WordUpdate, db: Session = Depends(get_db)):
    word = db.get(Word, word_id)
    if not word:
        raise HTTPException(status_code=404, detail="Word not found")

    normalized = normalize_word(payload.word)
    existing = db.scalar(select(Word).where(Word.normalized_word == normalized, Word.id != word_id))
    if existing:
        raise HTTPException(status_code=409, detail="Another word with same spelling exists")

    word.word = payload.word.strip()
    word.normalized_word = normalized
    word.meaning = payload.meaning.strip()
    word.difficulty = payload.difficulty
    word.is_active = payload.is_active
    db.commit()
    db.refresh(word)
    return word
