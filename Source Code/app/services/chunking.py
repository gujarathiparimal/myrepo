"""Chunking (US-06): cut page text into small overlapping pieces.

Why chunk? Embeddings work best on short passages, and we want to give the LLM
only the relevant pieces. Why overlap? A sentence cut at a chunk border still
appears whole in the neighbouring chunk, so no meaning is lost.
"""

from app.schemas.chunks import Chunk
from app.schemas.common import Grounding, PageText


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into pieces of at most `chunk_size` characters, sharing `overlap` characters.

    We try to end each piece at a paragraph or sentence boundary so chunks read naturally.
    """
    text = text.strip()
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            # Look for the last natural break inside the window.
            window = text[start:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "), window.rfind("\n"))
            # Only use the break if it is not too early (keeps chunks reasonably big).
            if cut > chunk_size * 0.5:
                end = start + cut + 1

        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= len(text):
            break
        # Step back by `overlap` characters, but always move forward to avoid an endless loop.
        start = max(end - overlap, start + 1)
    return pieces


def source_label(page: PageText) -> str:
    """The readable place a chunk comes from, shown next to every answer and citation."""
    if page.method == "topic_generated":
        return "Topic overview"
    if page.method == "docx":
        return f"Section {page.page_number}"  # Word files have no pages
    return f"Page {page.page_number}"


def build_chunks(
    pages: list[PageText],
    source_name: str,
    grounding: Grounding,
    chunk_size: int,
    overlap: int,
) -> list[Chunk]:
    """Turn pages into chunks that carry their metadata (source, page, id, grounding)."""
    chunks: list[Chunk] = []
    for page in pages:
        label = source_label(page)
        for index, piece in enumerate(split_text(page.text, chunk_size, overlap), start=1):
            chunks.append(
                Chunk(
                    chunk_id=f"p{page.page_number}-c{index}",
                    text=piece,
                    source_name=source_name,
                    page_or_section=label,
                    page_number=page.page_number,
                    grounding=grounding,
                )
            )
    return chunks
