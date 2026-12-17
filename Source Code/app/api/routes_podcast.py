"""API endpoints for the podcast: create it, and download the audio."""

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.config import Settings, get_settings
from app.core.errors import AppError
from app.core.session_store import SessionStore, get_session_store
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.podcast import Podcast
from app.services.podcast import audio_path_for, create_podcast
from app.tts.base import SpeechEngine
from app.tts.factory import get_fallback_speech_engine, get_speech_engine
from app.vectorstore.chroma_store import ChromaVectorStore, get_vector_store

router = APIRouter(tags=["Podcast"])


class AudioNotFoundError(AppError):
    status_code = 404
    code = "audio_not_found"


@router.post("/sessions/{session_id}/podcast", response_model=Podcast)
def create_session_podcast(
    session_id: str,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    llm: LLMClient = Depends(get_llm_client),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
    primary_speech: SpeechEngine = Depends(get_speech_engine),
    fallback_speech: SpeechEngine = Depends(get_fallback_speech_engine),
) -> Podcast:
    """Write the two-host script and turn it into audio (this takes about a minute)."""
    session = store.get(session_id)
    try:
        podcast = create_podcast(session, llm, vector_store, primary_speech, fallback_speech, settings)
        session.podcast = podcast
    finally:
        store.save(session)  # the study pack may have been created on the way, keep it either way
    return podcast


@router.get("/sessions/{session_id}/podcast/audio")
def download_podcast_audio(
    session_id: str,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
) -> FileResponse:
    """Stream the WAV file (the browser's audio player and the download button use this)."""
    store.get(session_id)  # also validates the id format and that the session exists
    path = audio_path_for(session_id, settings)
    if not path.exists():
        raise AudioNotFoundError("There is no podcast audio for this session yet.")
    return FileResponse(path, media_type="audio/wav", filename="podcast.wav")
