"""API response shapes for ingestion and session status."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Grounding, SessionStatus


class SessionInfo(BaseModel):
    """Summary of a session returned to the UI (it never includes the full text)."""

    session_id: str
    status: SessionStatus
    grounding: Grounding
    grounding_label: str  # human-readable label to display
    source_type: Literal["pdf", "docx", "image", "topic"]
    source_name: str
    title: str  # what the screens show as the name of the material: the topic, or else the file name
    podcast_ready: bool = False  # True when a podcast with audio was already created for this material
    topic: str | None = None
    page_count: int
    pages_needing_ocr: list[int]
    chunk_count: int
    warnings: list[str]
    message: str
    error_code: str | None = None
    error_message: str | None = None


class SessionSummary(BaseModel):
    """One line of the "earlier material" list."""

    session_id: str
    title: str
    source_type: Literal["pdf", "docx", "image", "topic"]
    chunk_count: int
    created_at: datetime
