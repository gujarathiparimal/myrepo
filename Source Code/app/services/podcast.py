"""The podcast feature as a whole: script + audio + saving the file (US-08, US-09)."""

import logging
from pathlib import Path

from app.config import Settings
from app.core.errors import AppError, SessionNotReadyError
from app.core.guardrails import GROUNDING_LABELS
from app.llm.base import LLMClient
from app.schemas.common import SessionStatus
from app.schemas.podcast import Podcast
from app.schemas.session import Session
from app.services.podcast_script import generate_podcast_script
from app.services.study_pack import ensure_study_pack
from app.services.tts_audio import synthesize_podcast
from app.tts.base import SpeechEngine
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


def audio_path_for(session_id: str, settings: Settings) -> Path:
    """Where the podcast WAV of a session is stored."""
    return settings.audio_dir / session_id / "podcast.wav"


def create_podcast(
    session: Session,
    llm: LLMClient,
    vector_store: ChromaVectorStore,
    primary_speech: SpeechEngine,
    fallback_speech: SpeechEngine | None,
    settings: Settings,
) -> Podcast:
    """Write the script, then try to turn it into audio.

    If audio cannot be made at all, the learner still gets the transcript and a clear
    message (FR-04: audio failures must not break the app).
    """
    if session.status != SessionStatus.READY:
        raise SessionNotReadyError("Your material is not ready yet. Please upload it first.")

    # A podcast with working audio is kept. Asking again (for example after reopening earlier
    # material) returns it, so no new AI or speech request is spent.
    existing = session.podcast
    if existing is not None and existing.audio_available and audio_path_for(session.session_id, settings).exists():
        logger.info("Session %s: reusing the podcast that was already created", session.session_id)
        return existing

    study_pack = ensure_study_pack(session, llm, vector_store, settings)
    script = generate_podcast_script(session, study_pack, llm, vector_store, settings)

    podcast = Podcast(
        session_id=session.session_id,
        grounding=session.grounding,
        grounding_label=GROUNDING_LABELS[session.grounding],
        title=script.title,
        turns=script.turns,
        audio_available=False,
    )

    try:
        audio = synthesize_podcast(script.turns, primary_speech, fallback_speech, settings)
    except AppError as exc:
        logger.error("Podcast audio could not be created: %s", exc.message)
        podcast.audio_message = "The audio could not be created right now, but you can read the transcript below."
        return podcast

    path = audio_path_for(session.session_id, settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio.wav_bytes)

    podcast.audio_available = True
    podcast.audio_url = f"/api/sessions/{session.session_id}/podcast/audio"
    podcast.audio_engine = audio.engine_name
    podcast.duration_seconds = round(audio.duration_seconds, 1)
    if audio.used_fallback:
        podcast.audio_message = "The natural voices were unavailable, so offline voices were used."
    logger.info(
        "Podcast for session %s ready: %.0fs of audio from '%s'",
        session.session_id,
        audio.duration_seconds,
        audio.engine_name,
    )
    return podcast
