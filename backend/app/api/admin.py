from __future__ import annotations

import os

from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ImportBatch, ImportItem, QuizAttempt, StepSubmission, StudentStepProgress, Word
from ..schemas import ImportItemUpdate, StepReviewOut, WordCreate, WordOut, WordUpdate
from ..security import require_admin
from ..services.parser import parse_csv, parse_pdf

router = APIRouter(prefix="/api/admin", tags=["admin"])

DEFAULT_SEED_PATH = os.getenv("DEFAULT_SEED_CSV", "/app/seed/Spelling_Bee_2026_Grade7_8.csv")


def normalize_word(value: str) -> str:
    return " ".join(value.strip().lower().split())


def create_import_batch(filename: str, parsed_lines, page_count: int, db: Session):
    batch = ImportBatch(filename=filename, page_count=page_count, line_count=len(parsed_lines))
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
        "filename": filename,
        "page_count": page_count,
        "line_count": len(parsed_lines),
        "pending_count": pending_count,
        "approved_count": approved_count,
    }


@router.post("/imports/upload")
async def upload_import_file(file: UploadFile = File(...), _user=Depends(require_admin), db: Session = Depends(get_db)):
    filename = file.filename or "upload"
    payload = await file.read()
    lower_name = filename.lower()

    if lower_name.endswith(".pdf"):
        parsed_lines, page_count = parse_pdf(payload)
    elif lower_name.endswith(".csv"):
        parsed_lines, page_count = parse_csv(payload)
    else:
        raise HTTPException(status_code=400, detail="Only PDF and CSV files are supported")

    return create_import_batch(filename, parsed_lines, page_count, db)


@router.post("/imports/seed-default")
def seed_default_csv(_user=Depends(require_admin), db: Session = Depends(get_db)):
    if not os.path.exists(DEFAULT_SEED_PATH):
        raise HTTPException(status_code=404, detail=f"Seed CSV not found at {DEFAULT_SEED_PATH}")

    with open(DEFAULT_SEED_PATH, "rb") as handle:
        parsed_lines, page_count = parse_csv(handle.read())

    return create_import_batch(os.path.basename(DEFAULT_SEED_PATH), parsed_lines, page_count, db)


@router.get("/imports")
def list_imports(_user=Depends(require_admin), db: Session = Depends(get_db)):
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
def dashboard(_user=Depends(require_admin), db: Session = Depends(get_db)):
    total_words = db.scalar(select(func.count()).select_from(Word)) or 0
    total_import_batches = db.scalar(select(func.count()).select_from(ImportBatch)) or 0
    pending_items = db.scalar(select(func.count()).select_from(ImportItem).where(ImportItem.status == "pending")) or 0
    total_attempts = db.scalar(select(func.count()).select_from(QuizAttempt)) or 0
    pending_step_reviews = db.scalar(select(func.count()).select_from(StepSubmission).where(StepSubmission.review_status == "pending")) or 0
    avg_score = db.scalar(select(func.avg(QuizAttempt.score_percent))) or 0
    recent_attempts = db.scalars(select(QuizAttempt).order_by(QuizAttempt.completed_at.desc()).limit(8)).all()

    return {
        "total_words": total_words,
        "total_import_batches": total_import_batches,
        "pending_items": pending_items,
        "pending_step_reviews": pending_step_reviews,
        "total_attempts": total_attempts,
        "average_score": round(float(avg_score), 2),
        "recent_attempts": [
            {
                "id": attempt.id,
                "step_number": db.scalar(select(StepSubmission.step_number).where(StepSubmission.attempt_id == attempt.id).limit(1)),
                "student_name": attempt.student_name,
                "mode": attempt.mode,
                "difficulty": attempt.difficulty,
                "score_percent": attempt.score_percent,
                "completed_at": attempt.completed_at,
            }
            for attempt in recent_attempts
        ],
    }


@router.get("/step-reviews", response_model=list[StepReviewOut])
def list_step_reviews(status: str | None = Query(default=None), _user=Depends(require_admin), db: Session = Depends(get_db)):
    stmt = (
        select(StepSubmission, QuizAttempt)
        .join(QuizAttempt, QuizAttempt.id == StepSubmission.attempt_id)
        .order_by(StepSubmission.submitted_at.desc())
    )
    if status:
        stmt = stmt.where(StepSubmission.review_status == status)

    rows = db.execute(stmt).all()
    return [
        StepReviewOut(
            submission_id=submission.id,
            student_name=submission.student_name,
            step_number=submission.step_number,
            review_status=submission.review_status,
            submitted_at=submission.submitted_at,
            reviewed_at=submission.reviewed_at,
            reviewed_by=submission.reviewed_by,
            score_percent=attempt.score_percent,
            correct_answers=attempt.correct_answers,
            total_questions=attempt.total_questions,
            mode=attempt.mode,
        )
        for submission, attempt in rows
    ]


@router.post("/step-reviews/{submission_id}/complete")
def complete_step_review(submission_id: int, admin=Depends(require_admin), db: Session = Depends(get_db)):
    submission = db.get(StepSubmission, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Step submission not found")
    if submission.review_status == "reviewed":
        return {"ok": True, "student_name": submission.student_name, "next_step": submission.step_number + 1}

    progress = db.scalar(select(StudentStepProgress).where(StudentStepProgress.student_name == submission.student_name))
    if not progress:
        progress = StudentStepProgress(
            student_name=submission.student_name,
            current_step=max(1, submission.step_number),
            unlocked_step=max(1, submission.step_number),
            pending_review_step=submission.step_number,
        )
        db.add(progress)
        db.flush()

    submission.review_status = "reviewed"
    submission.reviewed_by = admin.username
    submission.reviewed_at = datetime.utcnow()

    if progress.pending_review_step == submission.step_number:
        progress.pending_review_step = None
        progress.unlocked_step = max(progress.unlocked_step, submission.step_number + 1)
        progress.current_step = max(progress.current_step, submission.step_number + 1)

    db.commit()
    return {"ok": True, "student_name": submission.student_name, "next_step": progress.current_step}


@router.get("/imports/{batch_id}/items")
def get_import_items(batch_id: int, status: str | None = Query(default=None), _user=Depends(require_admin), db: Session = Depends(get_db)):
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
def update_import_item(item_id: int, payload: ImportItemUpdate, _user=Depends(require_admin), db: Session = Depends(get_db)):
    item = db.get(ImportItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Import item not found")

    item.parsed_word = payload.parsed_word
    item.parsed_meaning = payload.parsed_meaning
    item.status = payload.status
    db.commit()
    return {"ok": True}


@router.post("/imports/{batch_id}/commit")
def commit_import(batch_id: int, _user=Depends(require_admin), db: Session = Depends(get_db)):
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
def list_words(search: str | None = None, difficulty: str | None = None, _user=Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(Word).order_by(Word.word.asc())
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where((Word.word.ilike(term)) | (Word.meaning.ilike(term)))
    if difficulty:
        stmt = stmt.where(Word.difficulty == difficulty)
    return list(db.scalars(stmt).all())


@router.post("/words", response_model=WordOut)
def create_word(payload: WordCreate, _user=Depends(require_admin), db: Session = Depends(get_db)):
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
def update_word(word_id: int, payload: WordUpdate, _user=Depends(require_admin), db: Session = Depends(get_db)):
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
