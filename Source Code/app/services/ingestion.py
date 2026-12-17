"""Ingestion: turn the learner's input (file and/or topic) into an indexed session.

This is the "conductor" for FR-01 and FR-02. It calls the specialist modules in order:

    validate -> create session -> extract text (PDF / Word text, OCR, or topic notes)
             -> safety check -> chunk + embed + store in the vector DB -> READY
"""

import logging

from app.config import Settings
from app.core.errors import AppError, InvalidInputError, LLMError
from app.core.session_store import SessionStore
from app.llm.base import LLMClient
from app.prompts.topic_context import (
    REFUSAL_MARKER,
    SYSTEM_INSTRUCTION,
    build_topic_context_prompt,
)
from app.schemas.common import Grounding, PageText, SessionStatus
from app.schemas.session import Session
from app.services.extraction import extract_docx_sections, extract_pdf_pages, find_pages_needing_ocr
from app.services.indexing import index_session
from app.services.moderation import check_document_safety
from app.services.ocr import ocr_image_upload, ocr_scanned_pdf_pages
from app.services.validation import ValidatedFile, validate_topic, validate_upload
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)

MIN_TOPIC_CONTEXT_CHARS = 200  # shorter than this means the model did not really answer


def ingest_input(
    *,
    file_name: str | None,
    file_bytes: bytes | None,
    content_type: str | None,
    topic: str | None,
    settings: Settings,
    store: SessionStore,
    llm: LLMClient,
    vector_store: ChromaVectorStore,
) -> Session:
    """Validate the input, create a session, read its text and index it.

    Rules:
    - A file and/or a topic must be given.
    - If both are given, the FILE is the source of truth; the topic is only a title hint.
    - Validation errors are raised BEFORE a session is created.
    """
    topic = (topic or "").strip() or None
    # A browser sends an empty file name when no file was chosen.
    has_file = bool(file_name)

    if not has_file and topic is None:
        raise InvalidInputError(
            "Please upload a PDF/image file or enter a topic or chapter name.", code="no_input"
        )

    # 1. Validate (nothing is stored if this fails).
    clean_topic = validate_topic(topic, settings) if topic else None
    validated_file: ValidatedFile | None = None
    if has_file:
        validated_file = validate_upload(file_name, file_bytes or b"", content_type, settings)

    # 2. Create the session.
    if validated_file:
        source_type, source_name, grounding = validated_file.kind, validated_file.safe_filename, Grounding.DOCUMENT
    else:
        source_type, source_name, grounding = "topic", clean_topic or "", Grounding.TOPIC_GENERATED

    session = Session(
        session_id=store.new_session_id(),
        status=SessionStatus.EXTRACTING,
        grounding=grounding,
        source_type=source_type,
        source_name=source_name,
        topic=clean_topic,
    )
    store.save(session)
    logger.info("Session %s created: type=%s source=%s", session.session_id, source_type, source_name)

    # 3. Read the text, check it, index it. Any failure is recorded on the session,
    #    then re-raised so the API can show the message.
    try:
        _extract_text(session, validated_file, file_bytes or b"", clean_topic, settings, llm)
        session.status = SessionStatus.EXTRACTED
        store.save(session)

        if session.grounding == Grounding.DOCUMENT:
            session.warnings = check_document_safety(session.pages, llm, settings)

        session.status = SessionStatus.INDEXING
        store.save(session)
        session.chunk_count = index_session(session, llm, vector_store, settings)
        session.status = SessionStatus.READY
    except AppError as exc:
        session.status = SessionStatus.FAILED
        session.error_code = exc.code
        session.error_message = exc.message
        raise
    finally:
        store.save(session)  # always save, so the final status (ok or failed) is on disk

    logger.info(
        "Session %s ready: pages=%d chunks=%d warnings=%d",
        session.session_id,
        len(session.pages),
        session.chunk_count,
        len(session.warnings),
    )
    return session


def _extract_text(
    session: Session,
    validated_file: ValidatedFile | None,
    file_bytes: bytes,
    topic: str | None,
    settings: Settings,
    llm: LLMClient,
) -> None:
    """Fill `session.pages` using the right method for the input type."""
    if validated_file is None:
        # Topic only: the LLM writes baseline study notes (labelled as general knowledge).
        session.pages = [_generate_topic_context(topic or "", settings, llm)]
    elif validated_file.kind == "pdf":
        session.pages = extract_pdf_pages(file_bytes)
        session.pages_needing_ocr = find_pages_needing_ocr(session.pages, settings.min_chars_per_pdf_page)
        if session.pages_needing_ocr:
            # Scanned pages have no text layer, so we read them with the vision model.
            session.pages = ocr_scanned_pdf_pages(
                file_bytes, session.pages, session.pages_needing_ocr, llm, settings
            )
    elif validated_file.kind == "docx":
        # Word files contain real text, so no OCR (pictures inside the file are not read).
        session.pages = extract_docx_sections(file_bytes, settings)
    else:
        session.pages_needing_ocr = [1]
        session.pages = ocr_image_upload(file_bytes, validated_file.extension, llm)


def _generate_topic_context(topic: str, settings: Settings, llm: LLMClient) -> PageText:
    """Ask the LLM for baseline study notes about a topic (topic-only mode)."""
    answer = ""
    # The model occasionally refuses a perfectly good topic (seen in testing with
    # "Pythagorean theorem"). A truly unsuitable topic is refused every time, so asking
    # once more removes the random failures without weakening the safety rule.
    for _attempt in range(2):
        answer = llm.generate_text(
            prompt=build_topic_context_prompt(topic, settings.topic_context_words),
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
        ).strip()
        if REFUSAL_MARKER not in answer:
            break

    if REFUSAL_MARKER in answer:
        raise InvalidInputError(
            "That doesn't look like a study topic. Please enter a subject or chapter name.",
            code="not_a_study_topic",
        )
    if len(answer) < MIN_TOPIC_CONTEXT_CHARS:
        raise LLMError("The model did not return enough content for this topic. Please try again.")

    return PageText(page_number=1, text=answer, method="topic_generated")
