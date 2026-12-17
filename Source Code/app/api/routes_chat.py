"""API endpoint for chatting with the current material."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.session_store import SessionStore, get_session_store
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat import answer_question
from app.vectorstore.chroma_store import ChromaVectorStore, get_vector_store

router = APIRouter(tags=["Chat"])


@router.post("/sessions/{session_id}/chat", response_model=ChatResponse)
def chat(
    session_id: str,
    request: ChatRequest,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    llm: LLMClient = Depends(get_llm_client),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> ChatResponse:
    """Answer a question about the learner's material, with the places it came from."""
    session = store.get(session_id)
    return answer_question(session, request.message, request.history, llm, vector_store, settings)
