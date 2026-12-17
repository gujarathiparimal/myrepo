"""Quiz generation (US-10 / FR-05): Simple, Medium and Complex questions with a hidden answer key.

Steps: decide which questions we need (the "plan") -> pick source chunks -> ask the LLM
-> check every question -> shuffle MCQ options -> store the quiz with its answer key.
"""

import logging
import random
import re

from app.config import Settings
from app.core.errors import LLMError, SessionNotReadyError
from app.core.guardrails import GROUNDING_LABELS
from app.llm.base import LLMClient
from app.prompts.quiz import SYSTEM_INSTRUCTION, build_quiz_prompt
from app.schemas.chunks import RetrievedChunk, reading_order
from app.schemas.common import SessionStatus
from app.schemas.quiz import PublicQuestion, Quiz, QuizDraft, QuizPublic, QuizQuestion, QuestionDraft
from app.schemas.session import Session
from app.services.study_pack import select_chunks_for_overview
from app.utils.text import normalise_blank_answer
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)

MCQ_OPTION_COUNT = 4
MIN_ACCEPTED_FRACTION = 0.6  # accept the quiz if at least 60% of the planned questions are valid
BLANK_PATTERN = re.compile(r"_{3,}")  # the LLM writes the blank as a run of underscores
BLANK = "_____"  # we store every blank in this one form, so the screens can show it safely

# Question types used at each level. The first question of a level uses the first type, the
# second question the second type, and so on, starting again from the beginning when we run out.
TYPES_BY_DIFFICULTY = {
    "simple": ["mcq", "fill_blank"],  # recall: choose, or type the missing term
    "medium": ["mcq", "short_answer", "fill_blank"],
    "complex": ["short_answer"],  # reasoning needs a written answer
}


def build_quiz_plan(settings: Settings) -> list[tuple[str, str]]:
    """List the (difficulty, type) of each question, easiest first.

    With the default counts (3 simple, 3 medium, 2 complex) the plan is:
    simple: mcq, fill_blank, mcq - medium: mcq, short_answer, fill_blank - complex: short_answer x 2.
    """
    counts = {
        "simple": settings.quiz_simple_count,
        "medium": settings.quiz_medium_count,
        "complex": settings.quiz_complex_count,
    }
    plan: list[tuple[str, str]] = []
    for difficulty, types in TYPES_BY_DIFFICULTY.items():
        for number in range(counts[difficulty]):
            plan.append((difficulty, types[number % len(types)]))
    return plan


def marks_for(difficulty: str, settings: Settings) -> int:
    return {"simple": settings.marks_simple, "medium": settings.marks_medium, "complex": settings.marks_complex}[difficulty]


def generate_quiz(
    session: Session, llm: LLMClient, vector_store: ChromaVectorStore, settings: Settings
) -> Quiz:
    """Create a quiz for a ready session. Tries up to twice if too many questions are rejected."""
    if session.status != SessionStatus.READY:
        raise SessionNotReadyError("Your material is not ready yet. Please upload it first.")

    plan = build_quiz_plan(settings)
    chunks = select_chunks_for_overview(session, llm, vector_store, settings)
    chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    prompt = build_quiz_prompt(chunks, plan)

    best: list[QuizQuestion] = []
    for attempt in (1, 2):
        draft = llm.generate_json(prompt, QuizDraft, SYSTEM_INSTRUCTION, temperature=0.5)
        questions = check_questions(draft.questions, plan, chunk_by_id, settings)
        logger.info("Quiz attempt %d: %d of %d questions valid", attempt, len(questions), len(plan))
        if len(questions) > len(best):
            best = questions
        if len(best) == len(plan):
            break

    if len(best) < max(1, round(len(plan) * MIN_ACCEPTED_FRACTION)):
        raise LLMError("Could not build a reliable quiz from this material. Please try again.")

    # Number the questions q1, q2, ... in order.
    for number, question in enumerate(best, start=1):
        question.id = f"q{number}"

    return Quiz(
        session_id=session.session_id,
        grounding=session.grounding,
        questions=best,
        total_marks=sum(question.max_score for question in best),
    )


def check_questions(
    drafts: list[QuestionDraft],
    plan: list[tuple[str, str]],
    chunk_by_id: dict[str, RetrievedChunk],
    settings: Settings,
) -> list[QuizQuestion]:
    """Keep only questions that match their slot and pass every quality check."""
    valid = []
    for slot, draft in zip(plan, drafts):  # the LLM was asked for the questions in plan order
        question = check_one_question(draft, slot, chunk_by_id, settings)
        if question:
            valid.append(question)
    return valid


def check_one_question(
    draft: QuestionDraft,
    slot: tuple[str, str],
    chunk_by_id: dict[str, RetrievedChunk],
    settings: Settings,
) -> QuizQuestion | None:
    """Return a checked question, or None (and log why) if it must be rejected."""
    difficulty, question_type = slot
    text = draft.question.strip()
    problem = None

    if draft.difficulty.strip().lower() != difficulty or draft.type.strip().lower() != question_type:
        problem = "wrong difficulty or type"
    elif not text or not draft.expected_answer.strip() or not draft.explanation.strip():
        problem = "missing question, answer or explanation"

    options = [option.strip() for option in draft.options]
    correct_option: int | None = None
    if problem is None and question_type == "mcq":
        if len(options) != MCQ_OPTION_COUNT or len(set(options)) != MCQ_OPTION_COUNT or "" in options:
            problem = "mcq needs 4 different options"
        elif not 0 <= draft.correct_option < MCQ_OPTION_COUNT:
            problem = "correct option index out of range"
        else:
            options, correct_option = shuffle_options(options, draft.correct_option)
    elif problem is None and question_type == "fill_blank":
        problem = find_blank_problem(text, draft.expected_answer)
        text = BLANK_PATTERN.sub(BLANK, text)  # always the same blank, however many underscores the LLM wrote

    # Every question needs at least one marking point; fall back to the model answer itself.
    key_points = [point.strip() for point in draft.key_points if point.strip()]
    if not key_points or question_type == "fill_blank":
        key_points = [draft.expected_answer.strip()]  # a blank has exactly one "point": the missing word

    # The LLM must cite real chunks; questions we cannot trace to the source are dropped.
    valid_sources = [source for source in draft.sources if source in chunk_by_id]
    if problem is None and not valid_sources:
        problem = "no valid source chunk cited"

    if problem:
        logger.warning("Rejected %s %s question (%s): %.60s", difficulty, question_type, problem, text)
        return None

    cited_chunks = sorted((chunk_by_id[source] for source in set(valid_sources)), key=reading_order)
    return QuizQuestion(
        id="",  # numbered later
        difficulty=difficulty,
        type=question_type,
        question=text,
        options=options if question_type == "mcq" else [],
        correct_option=correct_option,
        expected_answer=draft.expected_answer.strip(),
        key_points=key_points,
        explanation=draft.explanation.strip(),
        source_refs=list(dict.fromkeys(chunk.page_or_section for chunk in cited_chunks)),
        max_score=marks_for(difficulty, settings),
    )


def find_blank_problem(question_text: str, expected_answer: str) -> str | None:
    """Return why a fill-in-the-blank question is not usable, or None if it is fine.

    Grading compares typed text with the expected answer, so the question must have exactly
    one blank and exactly one natural answer: a single word or number that is not given away.
    """
    if len(BLANK_PATTERN.findall(question_text)) != 1:
        return "a fill-in-the-blank question needs exactly one blank"

    answer = normalise_blank_answer(expected_answer)
    if not answer:
        return "the blank has no answer"
    if " " in answer:
        return "the answer must be a single word or number"

    words_in_question = re.findall(r"\w+", BLANK_PATTERN.sub(" ", question_text).casefold())
    if answer in words_in_question:
        return "the answer appears in the question"
    return None


def shuffle_options(options: list[str], correct_index: int) -> tuple[list[str], int]:
    """Randomly reorder the options and return the new position of the correct one.

    LLMs tend to put the right answer in the same place; shuffling removes that pattern.
    """
    correct_text = options[correct_index]
    shuffled = options[:]
    random.shuffle(shuffled)
    return shuffled, shuffled.index(correct_text)


def to_public_quiz(quiz: Quiz) -> QuizPublic:
    """The version of the quiz the learner may see: no answers, no rubric."""
    return QuizPublic(
        session_id=quiz.session_id,
        grounding=quiz.grounding,
        grounding_label=GROUNDING_LABELS[quiz.grounding],
        total_marks=quiz.total_marks,
        questions=[
            PublicQuestion(
                id=question.id,
                difficulty=question.difficulty,
                type=question.type,
                question=question.question,
                options=question.options,
                max_score=question.max_score,
            )
            for question in quiz.questions
        ],
    )
