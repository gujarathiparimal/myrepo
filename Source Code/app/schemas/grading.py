"""Data shapes for grading and the results screen (FR-07)."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.quiz import Difficulty, QuestionType

# "unanswered" is separate from "incorrect" so the learner can see which questions they skipped.
Verdict = Literal["correct", "partial", "incorrect", "unanswered"]


class SubmitAnswersRequest(BaseModel):
    """What the browser sends: the learner's answer for each question id.

    For multiple choice the answer is the text of the chosen option.
    Questions left out (or blank) count as unanswered.
    """

    answers: dict[str, str]


class GradeDraft(BaseModel):
    """What we ask the LLM to return for one short answer."""

    met_key_points: list[int]  # numbers (1, 2, ...) of the rubric points the answer covers
    feedback: str  # 1-2 sentences for the learner


class QuestionResult(BaseModel):
    """The outcome for one question, including the answer key (safe to show after submitting)."""

    question_id: str
    difficulty: Difficulty
    type: QuestionType
    question: str
    learner_answer: str  # empty if unanswered
    correct_answer: str
    score: int
    max_score: int
    verdict: Verdict
    feedback: str
    explanation: str
    met_key_points: list[str]  # short answers only
    missed_key_points: list[str]  # short answers only
    source_refs: list[str]


class DifficultyScore(BaseModel):
    """Score for one difficulty level (Simple / Medium / Complex)."""

    difficulty: Difficulty
    question_count: int
    score: int
    max_score: int


class QuizResult(BaseModel):
    session_id: str
    grounding_label: str
    total_score: int
    total_marks: int
    percentage: float
    breakdown: list[DifficultyScore]
    questions: list[QuestionResult]
