"""Data shapes for chunks (pieces of the document stored in the vector database)."""

from pydantic import BaseModel

from app.schemas.common import Grounding


class Chunk(BaseModel):
    """One piece of the document, with the metadata required by FR-02."""

    chunk_id: str  # e.g. "p3-c2" = page 3, second chunk of that page
    text: str
    source_name: str  # file name, or the topic
    page_or_section: str  # e.g. "Page 3" or "Topic overview"
    page_number: int
    grounding: Grounding


class RetrievedChunk(Chunk):
    """A chunk returned from a search, with its similarity score (higher = closer)."""

    score: float = 0.0


def reading_order(chunk: Chunk) -> tuple[int, int]:
    """Sort key that puts chunks in reading order: page number, then position on the page.

    The position is the number in the id ("p3-c2" -> 2).
    """
    index_on_page = int(chunk.chunk_id.split("-c")[-1])
    return (chunk.page_number, index_on_page)
