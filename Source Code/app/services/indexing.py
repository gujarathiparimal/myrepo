"""Indexing (US-06): chunk the text, embed the chunks, store them in the vector database."""

import logging

from app.config import Settings
from app.core.errors import ExtractionError
from app.llm.base import LLMClient
from app.schemas.session import Session
from app.services.chunking import build_chunks
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


def index_session(
    session: Session, llm: LLMClient, vector_store: ChromaVectorStore, settings: Settings
) -> int:
    """Index all pages of the session. Returns the number of chunks stored."""
    chunks = build_chunks(
        session.pages,
        source_name=session.source_name,
        grounding=session.grounding,
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    if not chunks:
        raise ExtractionError("There is no text to index. Please upload a different file.")

    logger.info("Session %s: embedding %d chunk(s)", session.session_id, len(chunks))
    embeddings = llm.embed_texts([chunk.text for chunk in chunks], is_query=False)

    vector_store.delete_session(session.session_id)  # start clean if this session is re-indexed
    vector_store.add_chunks(session.session_id, chunks, embeddings)
    return len(chunks)
