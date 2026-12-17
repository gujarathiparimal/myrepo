"""API endpoints for the quiz: create it, then submit answers to get graded."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.session_store import SessionStore, get_session_store
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.grading import QuizResult, SubmitAnswersRequest
from app.schemas.quiz import QuizPublic
from app.services.grading import grade_quiz
from app.services.question_gen import generate_quiz, to_public_quiz
from app.vectorstore.chroma_store import ChromaVectorStore, get_vector_store

router = APIRouter(tags=["Quiz"])


@router.post("/sessions/{session_id}/quiz", response_model=QuizPublic)
def create_quiz(
    session_id: str,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    llm: LLMClient = Depends(get_llm_client),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> QuizPublic:
    """Generate a Simple / Medium / Complex quiz. The response contains NO answers."""
    session = store.get(session_id)
    session.quiz = generate_quiz(session, llm, vector_store, settings)  # answer key stays on the server
    store.save(session)
    return to_public_quiz(session.quiz)


@router.post("/sessions/{session_id}/quiz/submit", response_model=QuizResult)
def submit_quiz(
    session_id: str,
    request: SubmitAnswersRequest,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    llm: LLMClient = Depends(get_llm_client),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> QuizResult:
    """Grade the learner's answers. The response includes the correct answers and explanations."""
    session = store.get(session_id)
    return grade_quiz(session, request.answers, llm, vector_store, settings)
