from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


Difficulty = Literal["easy", "medium", "hard", "any"]
Mode = Literal["match", "jumbled", "missing", "meaning", "mixed"]


class WordCreate(BaseModel):
    word: str = Field(min_length=1, max_length=120)
    meaning: str = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class WordUpdate(BaseModel):
    word: str = Field(min_length=1, max_length=120)
    meaning: str = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    is_active: bool = True


class WordOut(BaseModel):
    id: int
    word: str
    meaning: str
    difficulty: str
    is_active: bool
    source_doc: str | None = None

    class Config:
        from_attributes = True


class ImportItemUpdate(BaseModel):
    parsed_word: str | None = None
    parsed_meaning: str | None = None
    status: Literal["pending", "approved", "rejected"]


class QuizGenerateRequest(BaseModel):
    student_name: str = Field(min_length=1, max_length=100)
    mode: Mode
    difficulty: Difficulty = "any"
    count: int = Field(default=10, ge=1, le=50)
    timed_seconds: int | None = Field(default=None, ge=10, le=3600)
    weak_only: bool = False


class QuizQuestion(BaseModel):
    index: int
    word_id: int
    exercise_type: str
    prompt: str
    answer_hint: str | None = None
    options: list[str] = []


class QuizGenerateResponse(BaseModel):
    generated_at: datetime
    mode: str
    difficulty: str
    timed_seconds: int | None
    step_number: int
    step_size: int
    total_steps: int
    questions: list[QuizQuestion]


class QuizAnswerIn(BaseModel):
    word_id: int
    exercise_type: str
    prompt: str
    user_answer: str


class QuizSubmitRequest(BaseModel):
    student_name: str
    mode: str
    difficulty: str
    timed_seconds: int | None = None
    duration_seconds: int = 0
    answers: list[QuizAnswerIn]


class QuizSubmitResponse(BaseModel):
    attempt_id: int
    step_number: int
    total_questions: int
    correct_answers: int
    score_percent: float
    review_status: str
    review: list[dict]


class ProgressResponse(BaseModel):
    student_name: str
    attempts: int
    overall_accuracy: float
    current_step: int
    unlocked_step: int
    pending_review_step: int | None = None
    total_steps: int
    weak_words: list[dict]
    history: list[dict]


class StepReviewOut(BaseModel):
    submission_id: int
    student_name: str
    step_number: int
    review_status: str
    submitted_at: datetime
    reviewed_at: datetime | None = None
    reviewed_by: str | None = None
    score_percent: float
    correct_answers: int
    total_questions: int
    mode: str


class AuthLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class AuthUserOut(BaseModel):
    username: str
    role: Literal["admin", "student"]


class AuthLoginResponse(BaseModel):
    token: str
    user: AuthUserOut
