"""Data shapes for the study pack: key concepts and a structured summary (FR-03)."""

from pydantic import BaseModel

from app.schemas.common import Grounding


class Concept(BaseModel):
    """One key idea the learner should know."""

    name: str
    explanation: str
    sources: list[str]  # chunk ids the LLM used, e.g. ["p1-c1"] (checked by our code)


class SummarySection(BaseModel):
    """One heading of the summary with a few bullet points."""

    heading: str
    bullets: list[str]


class StudyPackDraft(BaseModel):
    """What we ask the LLM to return (this is the JSON schema we give it)."""

    concepts: list[Concept]
    summary: list[SummarySection]
    not_in_source: list[str]  # things the learner might expect but the source does not cover


class StudyPack(BaseModel):
    """The finished study pack sent to the UI."""

    session_id: str
    grounding: Grounding
    grounding_label: str
    concepts: list[Concept]
    summary: list[SummarySection]
    not_in_source: list[str]
    source_pages: list[str]  # readable references, e.g. ["Page 1", "Page 3"]
