"""Data shapes for the podcast (FR-04)."""

from pydantic import BaseModel

from app.schemas.common import Grounding

HOST_A = "Host A"  # the curious learner who asks the questions
HOST_B = "Host B"  # the tutor who explains


class PodcastTurn(BaseModel):
    """One thing said by one speaker."""

    speaker: str  # HOST_A or HOST_B
    text: str


class PodcastScriptDraft(BaseModel):
    """What we ask the LLM to return."""

    title: str
    turns: list[PodcastTurn]


class Podcast(BaseModel):
    """The podcast sent to the UI: the transcript, plus the audio if it could be made."""

    session_id: str
    grounding: Grounding
    grounding_label: str
    title: str
    turns: list[PodcastTurn]
    audio_available: bool
    audio_url: str | None = None  # where the UI downloads the audio from
    audio_engine: str | None = None  # "Gemini speech" or "Offline voices"
    audio_message: str | None = None  # explains why there is no audio, or that a fallback was used
    duration_seconds: float | None = None
