"""Session data: what the backend remembers about one learner's study session."""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Grounding, PageText, SessionStatus
from app.schemas.podcast import Podcast
from app.schemas.quiz import Quiz
from app.schemas.study import StudyPack


class Session(BaseModel):
    """Everything stored for one session. Saved as JSON in data/sessions/."""

    session_id: str
    status: SessionStatus = SessionStatus.CREATED
    grounding: Grounding
    source_type: Literal["pdf", "docx", "image", "topic"]
    source_name: str  # sanitized file name, or the topic text
    topic: str | None = None  # topic typed by the learner (may accompany a file)
    pages: list[PageText] = Field(default_factory=list)
    pages_needing_ocr: list[int] = Field(default_factory=list)
    chunk_count: int = 0
    warnings: list[str] = Field(default_factory=list)  # shown to the learner, e.g. suspicious text
    study_pack: StudyPack | None = None
    podcast: Podcast | None = None
    quiz: Quiz | None = None  # includes the answer key, so it never leaves the server
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
