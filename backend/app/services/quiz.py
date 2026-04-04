from __future__ import annotations

import random
import re
from difflib import SequenceMatcher

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ..models import StepSubmission, StudentStepProgress, StudentWordStat, Word


EXERCISES = ["match", "jumbled", "missing", "meaning"]
STEP_SIZE = 20
FIRST_LETTER_REVEAL_PROBABILITY = 0.08


def scramble_word(value: str) -> str:
    lowered = value.lower()
    parts = lowered.split()
    if len(parts) > 1:
        for _ in range(12):
            random.shuffle(parts)
            candidate = " ".join(parts)
            if candidate != lowered:
                return candidate
        return " ".join(parts)

    chars = list(lowered)
    if len(chars) < 3:
        return lowered
    for _ in range(12):
        random.shuffle(chars)
        candidate = "".join(chars)
        if candidate != lowered:
            return candidate
    return "".join(chars)


def missing_letters(value: str) -> str:
    if len(value) <= 3:
        hidden = list(value)
        if value and (not value[0].isalpha() or random.random() < FIRST_LETTER_REVEAL_PROBABILITY):
            hidden[0] = value[0]
        elif value:
            hidden[0] = "_"
        for idx in range(1, len(hidden)):
            if hidden[idx].isalpha():
                hidden[idx] = "_"
        return "".join(hidden)

    keep = {len(value) - 1}
    if value[0].isalpha() and random.random() < FIRST_LETTER_REVEAL_PROBABILITY:
        keep.add(0)
    hidden = []
    for idx, ch in enumerate(value):
        if idx == 0 and ch.isalpha() and idx not in keep:
            hidden.append("_")
        elif idx in keep or not ch.isalpha() or random.random() > 0.5:
            hidden.append(ch)
        else:
            hidden.append("_")
    if "_" not in hidden:
        hidden[len(value) // 2] = "_"
    return "".join(hidden)


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def meaning_correct(expected: str, given: str) -> bool:
    expected_n = normalize_text(expected)
    given_n = normalize_text(given)
    if expected_n == given_n:
        return True
    ratio = SequenceMatcher(None, expected_n, given_n).ratio()
    return ratio >= 0.62


def get_or_create_step_progress(db: Session, student_name: str) -> StudentStepProgress:
    progress = db.scalar(select(StudentStepProgress).where(StudentStepProgress.student_name == student_name))
    if progress:
        return progress

    progress = StudentStepProgress(student_name=student_name, current_step=1, unlocked_step=1, pending_review_step=None)
    db.add(progress)
    db.commit()
    db.refresh(progress)
    return progress


def count_total_steps(db: Session, difficulty: str) -> int:
    stmt = select(Word.id).where(Word.is_active.is_(True))
    if difficulty != "any":
        stmt = stmt.where(Word.difficulty == difficulty)
    total_words = len(list(db.scalars(stmt).all()))
    return max(1, (total_words + STEP_SIZE - 1) // STEP_SIZE)


def fetch_step_words(db: Session, difficulty: str, step_number: int) -> list[Word]:
    stmt = select(Word).where(Word.is_active.is_(True)).order_by(Word.id.asc())
    if difficulty != "any":
        stmt = stmt.where(Word.difficulty == difficulty)

    words = list(db.scalars(stmt).all())
    if not words:
        return []

    start = max(0, (step_number - 1) * STEP_SIZE)
    end = start + STEP_SIZE
    return words[start:end]


def fetch_words(db: Session, difficulty: str, count: int, student_name: str, weak_only: bool) -> list[Word]:
    stmt = select(Word).where(Word.is_active.is_(True))
    if difficulty != "any":
        stmt = stmt.where(Word.difficulty == difficulty)

    words = list(db.scalars(stmt).all())
    if not words:
        return []

    if weak_only:
        weak_ids = {
            s.word_id
            for s in db.scalars(
                select(StudentWordStat).where(
                    and_(
                        StudentWordStat.student_name == student_name,
                        StudentWordStat.attempts >= 2,
                        (StudentWordStat.correct * 1.0 / StudentWordStat.attempts) < 0.6,
                    )
                )
            ).all()
        }
        words = [w for w in words if w.id in weak_ids]

    random.shuffle(words)
    return words[:count]


def latest_step_submission(db: Session, student_name: str, step_number: int) -> StepSubmission | None:
    return db.scalar(
        select(StepSubmission)
        .where(StepSubmission.student_name == student_name, StepSubmission.step_number == step_number)
        .order_by(StepSubmission.submitted_at.desc())
    )


def build_question(word: Word, mode: str, all_words: list[Word]) -> dict:
    if mode == "mixed":
        mode = random.choice(EXERCISES)

    if mode == "match":
        options = [word.meaning]
        distractors = [w.meaning for w in all_words if w.id != word.id]
        random.shuffle(distractors)
        options.extend(distractors[:3])
        random.shuffle(options)
        return {
            "word_id": word.id,
            "exercise_type": "match",
            "prompt": f"Choose the correct meaning for: {word.word}",
            "options": options,
            "correct_answer": word.meaning,
            "answer_hint": None,
        }

    if mode == "jumbled":
        return {
            "word_id": word.id,
            "exercise_type": "jumbled",
            "prompt": f"Unscramble this word: {scramble_word(word.word)}",
            "options": [],
            "correct_answer": word.word,
            "answer_hint": None,
        }

    if mode == "missing":
        return {
            "word_id": word.id,
            "exercise_type": "missing",
            "prompt": f"Fill in the missing letters: {missing_letters(word.word.lower())}",
            "options": [],
            "correct_answer": word.word,
            "answer_hint": "Type the full word",
        }

    return {
        "word_id": word.id,
        "exercise_type": "meaning",
        "prompt": f"Write the meaning of: {word.word}",
        "options": [],
        "correct_answer": word.meaning,
        "answer_hint": "Short definition",
    }


def check_answer(exercise_type: str, expected: str, given: str) -> bool:
    if exercise_type in {"match", "jumbled", "missing"}:
        return normalize_text(expected) == normalize_text(given)
    return meaning_correct(expected, given)
