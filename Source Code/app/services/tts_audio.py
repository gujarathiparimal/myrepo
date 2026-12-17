"""Turning the podcast script into one audio file (US-09 / FR-04).

Try the main speech engine (natural Gemini voices). If it fails for any reason
(rate limit, no internet, no key), try the offline fallback. If that also fails, the
error is raised and the caller shows the transcript without audio.
"""

import logging
from dataclasses import dataclass

from app.config import Settings
from app.core.errors import AppError
from app.schemas.podcast import PodcastTurn
from app.tts.base import SpeechEngine
from app.utils.audio import wav_duration_seconds

logger = logging.getLogger(__name__)


@dataclass
class PodcastAudio:
    """The finished audio and how it was made."""

    wav_bytes: bytes
    engine_name: str
    duration_seconds: float
    used_fallback: bool


def synthesize_podcast(
    turns: list[PodcastTurn],
    primary: SpeechEngine,
    fallback: SpeechEngine | None,
    settings: Settings,
) -> PodcastAudio:
    """Make the audio with the main engine; switch to the fallback if that fails."""
    try:
        wav = primary.synthesize_podcast(turns)
        return PodcastAudio(wav, primary.name, wav_duration_seconds(wav), used_fallback=False)
    except AppError as primary_error:
        if fallback is None or not settings.tts_fallback_enabled:
            raise
        logger.warning("%s failed (%s). Trying %s.", primary.name, primary_error.message, fallback.name)

    wav = fallback.synthesize_podcast(turns)  # if this fails too, the error goes to the caller
    return PodcastAudio(wav, fallback.name, wav_duration_seconds(wav), used_fallback=True)
