"""Small shared data types used across the app."""

from enum import Enum

from pydantic import BaseModel


class Grounding(str, Enum):
    """Where the study content comes from."""

    DOCUMENT = "document"  # text from the learner's uploaded file
    TOPIC_GENERATED = "topic_generated"  # written by the LLM from a topic name


class SessionStatus(str, Enum):
    """How far a session has progressed (see Plan/03-flow-diagrams.md)."""

    CREATED = "created"
    VALIDATING = "validating"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"  # text read from the file/topic
    INDEXING = "indexing"  # chunking + embedding + storing in the vector DB
    READY = "ready"  # indexed; study pack, podcast and quiz can be generated
    FAILED = "failed"


class PageText(BaseModel):
    """Text of one page (or one Word section / one image / one topic overview).

    `method` records how the text was obtained: "text" (read directly from a
    digital PDF), "docx" (a section of a Word file), "ocr" (read from an image
    by the vision model) or "topic_generated" (written by the LLM).
    """

    page_number: int
    text: str
    method: str = "text"
