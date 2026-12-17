"""API endpoint for the study pack (key concepts + summary)."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.session_store import SessionStore, get_session_store
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.study import StudyPack
from app.services.study_pack import ensure_study_pack
from app.vectorstore.chroma_store import ChromaVectorStore, get_vector_store

router = APIRouter(tags=["Study pack"])


@router.post("/sessions/{session_id}/study-pack", response_model=StudyPack)
def create_study_pack(
    session_id: str,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    llm: LLMClient = Depends(get_llm_client),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> StudyPack:
    """Return the key concepts and structured summary of a ready session.

    The pack is created once and kept, so reopening earlier material is instant and costs no AI call.
    """
    session = store.get(session_id)
    study_pack = ensure_study_pack(session, llm, vector_store, settings)  # also kept for the podcast and quiz
    store.save(session)
    return study_pack
