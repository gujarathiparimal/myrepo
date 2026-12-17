"""API endpoints for starting a session (upload / topic) and checking its status.

Routes are intentionally thin: they receive the request, call a service
function, and shape the response. The real work is in app/services/.
"""

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.config import Settings, get_settings
from app.core.guardrails import GROUNDING_LABELS
from app.core.session_store import SessionStore, get_session_store
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.common import SessionStatus
from app.schemas.ingest import SessionInfo, SessionSummary
from app.schemas.session import Session
from app.services.ingestion import ingest_input
from app.vectorstore.chroma_store import ChromaVectorStore, get_vector_store

router = APIRouter(tags=["Ingestion"])


def session_title(session: Session) -> str:
    """The name shown to the learner: the topic they typed, otherwise the file name."""
    return session.topic or session.source_name


def session_to_info(session: Session) -> SessionInfo:
    """Convert the stored Session into the summary sent to the UI."""
    if session.status == SessionStatus.FAILED:
        message = session.error_message or "Processing failed."
    elif session.status == SessionStatus.READY:
        unit = "section" if session.source_type == "docx" else "page"  # Word files have no pages
        message = f"Your material is ready: {len(session.pages)} {unit}(s), {session.chunk_count} searchable chunk(s)."
    else:
        message = f"Processing: {session.status.value}."

    return SessionInfo(
        session_id=session.session_id,
        status=session.status,
        grounding=session.grounding,
        grounding_label=GROUNDING_LABELS[session.grounding],
        source_type=session.source_type,
        source_name=session.source_name,
        title=session_title(session),
        podcast_ready=session.podcast is not None and session.podcast.audio_available,
        topic=session.topic,
        page_count=len(session.pages),
        pages_needing_ocr=session.pages_needing_ocr,
        chunk_count=session.chunk_count,
        warnings=session.warnings,
        message=message,
        error_code=session.error_code,
        error_message=session.error_message,
    )


# This is a normal `def` (not `async def`) on purpose: FastAPI runs it in a worker
# thread, so slow blocking work (PDF parsing, LLM calls) does not freeze the server.
@router.post("/ingest", response_model=SessionInfo)
def ingest(
    file: UploadFile | None = File(default=None, description="PDF, Word (.docx), PNG, JPG or JPEG study file"),
    topic: str | None = Form(default=None, description="Topic or chapter name"),
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    llm: LLMClient = Depends(get_llm_client),
    vector_store: ChromaVectorStore = Depends(get_vector_store),
) -> SessionInfo:
    """Start a study session from a file, a topic, or both."""
    file_name = file.filename if file else None
    file_bytes = None
    if file and file_name:
        # Read at most limit+1 bytes: enough to detect "too big" without loading a huge file.
        file_bytes = file.file.read(settings.max_upload_bytes + 1)

    session = ingest_input(
        file_name=file_name,
        file_bytes=file_bytes,
        content_type=file.content_type if file else None,
        topic=topic,
        settings=settings,
        store=store,
        llm=llm,
        vector_store=vector_store,
    )
    return session_to_info(session)


@router.get("/sessions", response_model=list[SessionSummary])
def list_materials(
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
) -> list[SessionSummary]:
    """The learner's earlier materials that are ready to use, newest first."""
    ready_sessions = [session for session in store.list_sessions() if session.status == SessionStatus.READY]
    return [
        SessionSummary(
            session_id=session.session_id,
            title=session_title(session),
            source_type=session.source_type,
            chunk_count=session.chunk_count,
            created_at=session.created_at,
        )
        for session in ready_sessions[: settings.recent_materials_limit]
    ]


@router.get("/sessions/{session_id}", response_model=SessionInfo)
def get_session(
    session_id: str,
    store: SessionStore = Depends(get_session_store),
) -> SessionInfo:
    """Return the current status of a session."""
    return session_to_info(store.get(session_id))
