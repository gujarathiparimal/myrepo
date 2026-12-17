"""Grading (US-13 / FR-07): score the learner's answers and explain the result.

How each kind of answer is graded:
- Blank answer      -> 0 marks, "unanswered". No LLM call (nothing to judge, and it saves quota).
- Multiple choice   -> compared with the correct option by our own code. Always the same result.
- Fill in the blank -> typed word compared with the expected word by our own code, ignoring capital
                       letters, extra spaces and punctuation at the ends. No synonyms (agreed scope).
- Short answer      -> the LLM decides WHICH rubric key points the answer covers, and our code
                       turns that into marks. The LLM never picks the number itself, so the score
                       can not go above the maximum and the same answer is scored the same way.
"""

import logging
import math

from app.config import Settings
from app.core.errors import InvalidInputError, SessionNotReadyError
from app.core.guardrails import GROUNDING_LABELS, find_injection_phrases
from app.llm.base import LLMClient
from app.prompts.grading import SYSTEM_INSTRUCTION, build_grading_prompt
from app.schemas.grading import DifficultyScore, GradeDraft, QuestionResult, QuizResult, Verdict
from app.schemas.quiz import QuizQuestion
from app.schemas.session import Session
from app.services.retrieval import retrieve_chunks
from app.utils.text import normalise_blank_answer
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)

DIFFICULTY_ORDER = ["simple", "medium", "complex"]


def grade_quiz(
    session: Session,
    answers: dict[str, str],
    llm: LLMClient,
    vector_store: ChromaVectorStore,
    settings: Settings,
) -> QuizResult:
    """Grade every question of the session's quiz and build the results."""
    if session.quiz is None:
        raise SessionNotReadyError("There is no quiz to grade yet. Please create the quiz first.")

    check_submitted_answers(session, answers, settings)

    results = []
    for question in session.quiz.questions:
        answer = answers.get(question.id, "").strip()
        if not answer:
            results.append(grade_unanswered(question))
        elif question.type == "mcq":
            results.append(grade_mcq(question, answer))
        elif question.type == "fill_blank":
            results.append(grade_fill_blank(question, answer))
        else:
            results.append(grade_short_answer(session.session_id, question, answer, llm, vector_store, settings))

    result = build_result(session, results)
    logger.info(
        "Graded session %s: %d/%d marks (%.1f%%)",
        session.session_id, result.total_score, result.total_marks, result.percentage,
    )
    return result


def check_submitted_answers(session: Session, answers: dict[str, str], settings: Settings) -> None:
    """Reject answers for questions that do not exist, and answers that are too long."""
    known_ids = {question.id for question in session.quiz.questions}
    unknown_ids = [question_id for question_id in answers if question_id not in known_ids]
    if unknown_ids:
        raise InvalidInputError("Some answers do not belong to this quiz. Please reload the quiz and try again.")
    for answer in answers.values():
        if len(answer) > settings.max_answer_chars:
            raise InvalidInputError(f"Each answer can be at most {settings.max_answer_chars} characters long.")


# ---------- one question ----------

def grade_unanswered(question: QuizQuestion) -> QuestionResult:
    return make_result(question, learner_answer="", score=0, verdict="unanswered", feedback="You did not answer this question.")


def grade_mcq(question: QuizQuestion, answer: str) -> QuestionResult:
    """Multiple choice is simple: the chosen option is either the correct one or it is not."""
    correct_text = question.options[question.correct_option]
    if answer == correct_text:
        return make_result(question, answer, question.max_score, "correct", "Correct.")
    return make_result(question, answer, 0, "incorrect", "Not quite. The correct answer is: " + correct_text)


def grade_fill_blank(question: QuizQuestion, answer: str) -> QuestionResult:
    """The typed word is either the expected word (after normalising both) or it is not."""
    if normalise_blank_answer(answer) == normalise_blank_answer(question.expected_answer):
        return make_result(question, answer, question.max_score, "correct", "Correct.")
    return make_result(question, answer, 0, "incorrect", "Not quite. The missing word is: " + question.expected_answer)


def grade_short_answer(
    session_id: str,
    question: QuizQuestion,
    answer: str,
    llm: LLMClient,
    vector_store: ChromaVectorStore,
    settings: Settings,
) -> QuestionResult:
    """Ask the LLM which key points the answer covers, then compute the marks ourselves."""
    suspicious = find_injection_phrases(answer)
    if suspicious:
        # We still grade it: the answer is wrapped as data, so the phrase has no power over the grader.
        logger.warning("Session %s: answer to %s contains instruction-like text: %s", session_id, question.id, suspicious)

    evidence = retrieve_chunks(session_id, question.question, llm, vector_store, settings.grading_evidence_chunks)
    prompt = build_grading_prompt(question, answer, evidence)
    draft = llm.generate_json(prompt, GradeDraft, SYSTEM_INSTRUCTION, temperature=settings.grading_temperature)

    met_numbers = valid_key_point_numbers(draft.met_key_points, len(question.key_points))
    score = score_from_key_points(len(met_numbers), len(question.key_points), question.max_score)
    met = [question.key_points[number - 1] for number in met_numbers]
    missed = [point for number, point in enumerate(question.key_points, start=1) if number not in met_numbers]

    logger.info("Session %s: %s graded %d/%d (%d of %d key points)",
                session_id, question.id, score, question.max_score, len(met), len(question.key_points))
    return make_result(
        question, answer, score, verdict_for(score, question.max_score),
        draft.feedback.strip() or "Your answer was graded against the key points.",
        met_key_points=met, missed_key_points=missed,
    )


def valid_key_point_numbers(numbers: list[int], key_point_count: int) -> set[int]:
    """Keep only real rubric numbers (1..count). The LLM may repeat or invent numbers."""
    return {number for number in numbers if 1 <= number <= key_point_count}


def score_from_key_points(met_count: int, total_count: int, max_score: int) -> int:
    """Marks in proportion to the key points met, rounded to the nearest whole mark (0.5 rounds up)."""
    if total_count == 0:
        return 0
    return min(max_score, math.floor(max_score * met_count / total_count + 0.5))


def verdict_for(score: int, max_score: int) -> Verdict:
    if score >= max_score:
        return "correct"
    if score > 0:
        return "partial"
    return "incorrect"


def make_result(
    question: QuizQuestion,
    learner_answer: str,
    score: int,
    verdict: Verdict,
    feedback: str,
    met_key_points: list[str] | None = None,
    missed_key_points: list[str] | None = None,
) -> QuestionResult:
    correct_answer = question.options[question.correct_option] if question.type == "mcq" else question.expected_answer
    return QuestionResult(
        question_id=question.id,
        difficulty=question.difficulty,
        type=question.type,
        question=question.question,
        learner_answer=learner_answer,
        correct_answer=correct_answer,
        score=score,
        max_score=question.max_score,
        verdict=verdict,
        feedback=feedback,
        explanation=question.explanation,
        met_key_points=met_key_points or [],
        missed_key_points=missed_key_points or [],
        source_refs=question.source_refs,
    )


# ---------- totals ----------

def build_result(session: Session, results: list[QuestionResult]) -> QuizResult:
    """Add up the marks: overall, as a percentage, and per difficulty level."""
    total_score = sum(result.score for result in results)
    total_marks = sum(result.max_score for result in results)

    breakdown = []
    for difficulty in DIFFICULTY_ORDER:
        group = [result for result in results if result.difficulty == difficulty]
        if group:
            breakdown.append(DifficultyScore(
                difficulty=difficulty,
                question_count=len(group),
                score=sum(result.score for result in group),
                max_score=sum(result.max_score for result in group),
            ))

    return QuizResult(
        session_id=session.session_id,
        grounding_label=GROUNDING_LABELS[session.grounding],
        total_score=total_score,
        total_marks=total_marks,
        percentage=round(100 * total_score / total_marks, 1) if total_marks else 0.0,
        breakdown=breakdown,
        questions=results,
    )
