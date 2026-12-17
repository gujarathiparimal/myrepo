"""Creates the speech engines used by the app (FastAPI dependencies)."""

from app.config import get_settings
from app.tts.base import SpeechEngine
from app.tts.gemini_tts import GeminiSpeechEngine
from app.tts.offline_tts import OfflineSpeechEngine

_primary: SpeechEngine | None = None
_fallback: SpeechEngine | None = None


def get_speech_engine() -> SpeechEngine:
    """The main engine (Gemini speech)."""
    global _primary
    if _primary is None:
        _primary = GeminiSpeechEngine(get_settings())
    return _primary


def get_fallback_speech_engine() -> SpeechEngine:
    """The backup engine (offline Windows voices), used if the main one fails."""
    global _fallback
    if _fallback is None:
        _fallback = OfflineSpeechEngine(get_settings())
    return _fallback
