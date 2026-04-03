from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import QuizAnswer, QuizAttempt, StudentWordStat, Word
from ..schemas import ProgressResponse, QuizGenerateRequest, QuizGenerateResponse, QuizQuestion, QuizSubmitRequest, QuizSubmitResponse
from ..security import require_student_or_admin
from ..services.quiz import build_question, check_answer, fetch_words

router = APIRouter(prefix="/api", tags=["quiz"])


@router.post("/quiz/generate", response_model=QuizGenerateResponse)
def generate_quiz(payload: QuizGenerateRequest, user=Depends(require_student_or_admin), db: Session = Depends(get_db)):
    student_name = user.username
    words = fetch_words(db, payload.difficulty, payload.count, student_name, payload.weak_only)
    if not words:
        raise HTTPException(status_code=404, detail="No words available for this quiz setup")

    full_pool = fetch_words(db, payload.difficulty, 500, student_name, False)
    questions: list[QuizQuestion] = []

    for idx, word in enumerate(words, start=1):
        q = build_question(word, payload.mode, full_pool)
        questions.append(
            QuizQuestion(
                index=idx,
                word_id=q["word_id"],
                exercise_type=q["exercise_type"],
                prompt=q["prompt"],
                options=q["options"],
                answer_hint=q.get("answer_hint"),
            )
        )

    return QuizGenerateResponse(
        generated_at=datetime.utcnow(),
        mode=payload.mode,
        difficulty=payload.difficulty,
        timed_seconds=payload.timed_seconds,
        questions=questions,
    )


@router.post("/quiz/submit", response_model=QuizSubmitResponse)
def submit_quiz(payload: QuizSubmitRequest, user=Depends(require_student_or_admin), db: Session = Depends(get_db)):
    if not payload.answers:
        raise HTTPException(status_code=400, detail="Quiz answers are required")

    correct = 0
    answer_models: list[QuizAnswer] = []
    review: list[dict] = []

    for answer in payload.answers:
        word = db.get(Word, answer.word_id)
        if not word:
            raise HTTPException(status_code=404, detail=f"Word id {answer.word_id} not found")

        correct_answer = word.meaning if answer.exercise_type in {"match", "meaning"} else word.word
        is_correct = check_answer(answer.exercise_type, correct_answer, answer.user_answer)
        if is_correct:
            correct += 1

        review.append(
            {
                "word_id": word.id,
                "word": word.word,
                "meaning": word.meaning,
                "exercise_type": answer.exercise_type,
                "prompt": answer.prompt,
                "user_answer": answer.user_answer,
                "correct_answer": correct_answer,
                "is_correct": is_correct,
            }
        )

        answer_models.append(
            QuizAnswer(
                word_id=answer.word_id,
                exercise_type=answer.exercise_type,
                prompt=answer.prompt,
                correct_answer=correct_answer,
                user_answer=answer.user_answer,
                is_correct=is_correct,
            )
        )

    total = len(answer_models)
    score = round((correct / total) * 100, 2)
    now = datetime.utcnow()

    attempt = QuizAttempt(
        student_name=user.username,
        mode=payload.mode,
        difficulty=payload.difficulty,
        timed_seconds=payload.timed_seconds,
        total_questions=total,
        correct_answers=correct,
        score_percent=score,
        started_at=now,
        completed_at=now,
        duration_seconds=payload.duration_seconds,
        answers=answer_models,
    )
    db.add(attempt)
    db.flush()

    for answer in answer_models:
        stat = db.scalar(
            select(StudentWordStat).where(
                and_(
                    StudentWordStat.student_name == user.username,
                    StudentWordStat.word_id == answer.word_id,
                )
            )
        )
        if not stat:
            stat = StudentWordStat(student_name=user.username, word_id=answer.word_id, attempts=0, correct=0)
            db.add(stat)

        stat.attempts += 1
        if answer.is_correct:
            stat.correct += 1
        stat.last_seen = now

    db.commit()

    return QuizSubmitResponse(
        attempt_id=attempt.id,
        total_questions=total,
        correct_answers=correct,
        score_percent=score,
        review=review,
    )


@router.get("/students/{student_name}/progress", response_model=ProgressResponse)
def student_progress(student_name: str, user=Depends(require_student_or_admin), db: Session = Depends(get_db)):
    if user.role != "admin" and student_name != user.username:
        raise HTTPException(status_code=403, detail="You can only access your own progress")

    attempts = db.scalars(
        select(QuizAttempt).where(QuizAttempt.student_name == student_name).order_by(QuizAttempt.completed_at.desc()).limit(20)
    ).all()

    total_attempts = len(attempts)
    overall_accuracy = round(sum(a.score_percent for a in attempts) / total_attempts, 2) if total_attempts else 0.0

    weak_rows = db.execute(
        select(
            StudentWordStat.word_id,
            StudentWordStat.attempts,
            StudentWordStat.correct,
            Word.word,
            Word.meaning,
            (StudentWordStat.correct * 1.0 / func.nullif(StudentWordStat.attempts, 0)).label("accuracy"),
        )
        .join(Word, Word.id == StudentWordStat.word_id)
        .where(StudentWordStat.student_name == student_name)
        .order_by(func.coalesce((StudentWordStat.correct * 1.0 / func.nullif(StudentWordStat.attempts, 0)), 0).asc())
        .limit(15)
    ).all()

    weak_words = [
        {
            "word_id": row.word_id,
            "word": row.word,
            "meaning": row.meaning,
            "attempts": row.attempts,
            "correct": row.correct,
            "accuracy": round(float(row.accuracy or 0), 2),
        }
        for row in weak_rows
        if row.attempts >= 2 and (row.accuracy or 0) < 0.6
    ]

    history = [
        {
            "attempt_id": a.id,
            "mode": a.mode,
            "difficulty": a.difficulty,
            "score_percent": a.score_percent,
            "total_questions": a.total_questions,
            "correct_answers": a.correct_answers,
            "duration_seconds": a.duration_seconds,
            "timed_seconds": a.timed_seconds,
            "completed_at": a.completed_at,
        }
        for a in attempts
    ]

    return ProgressResponse(
        student_name=student_name,
        attempts=total_attempts,
        overall_accuracy=overall_accuracy,
        weak_words=weak_words,
        history=history,
    )
