"""The speech (text-to-speech) interface.

Like `LLMClient` for the language model, `SpeechEngine` hides which service turns
text into audio. We have two:
- Gemini speech: natural voices; the whole conversation in ONE request (the free tier
  allows very few requests per day, so fewer requests matters).
- Offline Windows voices: robotic, but always available (the fallback).
"""

from abc import ABC, abstractmethod

from app.schemas.podcast import PodcastTurn


class SpeechEngine(ABC):
    """Turns a two-host script into audio."""

    name: str  # shown to the learner, e.g. "Gemini speech"

    @abstractmethod
    def synthesize_podcast(self, turns: list[PodcastTurn]) -> bytes:
        """Return the whole conversation as one WAV file (Host A and Host B use different voices)."""
