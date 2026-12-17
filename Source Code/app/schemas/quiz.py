"""Data shapes for the quiz (FR-05).

Two views of every question:
- `QuizQuestion`    : the full question WITH the answer key. Stays on the server.
- `PublicQuestion`  : what the learner's screen receives (no answers, no rubric).
"""

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Grounding

Difficulty = Literal["simple", "medium", "complex"]
# mcq = choose one option; fill_blank = type the one missing word or number; short_answer = 1-3 sentences
QuestionType = Literal["mcq", "fill_blank", "short_answer"]


class QuestionDraft(BaseModel):
    """One question exactly as we ask the LLM to return it."""

    difficulty: str
    type: str
    question: str
    options: list[str]  # 4 options for mcq, empty for the other types
    correct_option: int  # index into options for mcq, -1 for the other types
    expected_answer: str  # the model answer (for fill_blank: just the missing word or number)
    key_points: list[str]  # the ideas a good answer must contain (the rubric)
    explanation: str  # why the answer is right
    sources: list[str]  # chunk ids that support the answer


class QuizDraft(BaseModel):
    questions: list[QuestionDraft]


class QuizQuestion(BaseModel):
    """A checked question with its answer key (server side only)."""

    id: str
    difficulty: Difficulty
    type: QuestionType
    question: str
    options: list[str]
    correct_option: int | None  # None for short answers
    expected_answer: str
    key_points: list[str]
    explanation: str
    source_refs: list[str]  # readable, e.g. ["Page 2"]
    max_score: int


class Quiz(BaseModel):
    """The whole quiz, stored in the session."""

    session_id: str
    grounding: Grounding
    questions: list[QuizQuestion]
    total_marks: int


class PublicQuestion(BaseModel):
    """What the learner sees: no answer, no rubric, no sources."""

    id: str
    difficulty: Difficulty
    type: QuestionType
    question: str
    options: list[str]
    max_score: int


class QuizPublic(BaseModel):
    session_id: str
    grounding: Grounding
    grounding_label: str
    total_marks: int
    questions: list[PublicQuestion]
