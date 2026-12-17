"""Study pack generation (US-07 / FR-03): key concepts + structured summary.

Steps: pick the right chunks from the vector DB -> ask the LLM for JSON ->
check the LLM's citations -> build the response.
"""

import logging

from app.config import Settings
from app.core.errors import LLMError, SessionNotReadyError
from app.core.guardrails import GROUNDING_LABELS
from app.llm.base import LLMClient
from app.prompts.study_pack import OVERVIEW_QUERIES, SYSTEM_INSTRUCTION, build_study_pack_prompt
from app.schemas.chunks import RetrievedChunk, reading_order
from app.schemas.common import SessionStatus
from app.schemas.session import Session
from app.schemas.study import StudyPack, StudyPackDraft
from app.services.retrieval import retrieve_chunks
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


def select_chunks_for_overview(
    session: Session, llm: LLMClient, vector_store: ChromaVectorStore, settings: Settings
) -> list[RetrievedChunk]:
    """Choose which chunks the LLM will see.

    - Short material (within the limit): use every chunk, so nothing is missed.
    - Long material: search the vector DB with several "overview" questions and keep
      the best matches, so the prompt stays small (this is RAG at work).
    """
    limit = settings.study_context_chunks
    all_chunks = vector_store.get_all(session.session_id)
    if len(all_chunks) <= limit:
        return all_chunks

    chosen: dict[str, RetrievedChunk] = {}
    for query in OVERVIEW_QUERIES:
        for chunk in retrieve_chunks(session.session_id, query, llm, vector_store, settings.retrieval_top_k):
            chosen.setdefault(chunk.chunk_id, chunk)
    selected = list(chosen.values())[:limit]
    return sorted(selected, key=reading_order)  # keep the original reading order


def ensure_study_pack(
    session: Session, llm: LLMClient, vector_store: ChromaVectorStore, settings: Settings
) -> StudyPack:
    """Return the session's study pack, creating it first if needed (the podcast uses it).

    The caller is responsible for saving the session afterwards.
    """
    if session.study_pack is None:
        session.study_pack = generate_study_pack(session, llm, vector_store, settings)
    return session.study_pack


def generate_study_pack(
    session: Session, llm: LLMClient, vector_store: ChromaVectorStore, settings: Settings
) -> StudyPack:
    """Build the study pack for a ready session."""
    if session.status != SessionStatus.READY:
        raise SessionNotReadyError("Your material is not ready yet. Please upload it first.")

    chunks = select_chunks_for_overview(session, llm, vector_store, settings)
    draft = llm.generate_json(
        build_study_pack_prompt(chunks),
        StudyPackDraft,
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.2,
    )

    # The LLM must cite chunk ids. We only trust ids that really exist, and we drop
    # concepts that cannot be traced to the source (a simple anti-hallucination check).
    chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    traceable_concepts = []
    for concept in draft.concepts:
        valid_sources = [source for source in concept.sources if source in chunk_by_id]
        if valid_sources:
            concept.sources = valid_sources
            traceable_concepts.append(concept)
        else:
            logger.warning("Dropped concept '%s': no valid source chunk cited", concept.name)

    if not traceable_concepts or not draft.summary:
        raise LLMError("Could not build a reliable study pack from this material. Please try again.")

    cited = {source for concept in traceable_concepts for source in concept.sources}
    cited_chunks = sorted((chunk_by_id[chunk_id] for chunk_id in cited), key=reading_order)
    source_pages = list(dict.fromkeys(chunk.page_or_section for chunk in cited_chunks))

    logger.info(
        "Study pack for session %s: %d concepts, %d summary sections",
        session.session_id,
        len(traceable_concepts),
        len(draft.summary),
    )
    return StudyPack(
        session_id=session.session_id,
        grounding=session.grounding,
        grounding_label=GROUNDING_LABELS[session.grounding],
        concepts=traceable_concepts,
        summary=draft.summary,
        not_in_source=draft.not_in_source,
        source_pages=source_pages,
    )
