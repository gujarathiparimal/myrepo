"""Chat with the current material (US-22): a small RAG question-answering tutor.

For every question:  retrieve the best chunks -> ask the LLM to answer from them -> check the citations.
- Document sessions: the answer must be supported by cited chunks, otherwise we say
  "not in your material" instead of guessing (guardrail: no fabrication).
- Topic-only sessions: the indexed text is only a short overview, so the answer may add general
  knowledge; the reply is labelled as such.
"""

import logging

from app.config import Settings
from app.core.errors import InvalidInputError, LLMError, SessionNotReadyError
from app.core.guardrails import GROUNDING_LABELS, find_injection_phrases
from app.llm.base import LLMClient
from app.prompts.chat import build_chat_prompt, build_system_instruction
from app.schemas.chat import ChatDraft, ChatResponse, ChatTurn
from app.schemas.chunks import RetrievedChunk, reading_order
from app.schemas.common import Grounding, SessionStatus
from app.schemas.session import Session
from app.services.retrieval import retrieve_chunks
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)

NOT_IN_MATERIAL_MESSAGE = (
    "I could not find that in your study material, so I can't answer it from there. "
    "Try asking in different words, or add the material that covers it."
)


def answer_question(
    session: Session,
    message: str,
    history: list[ChatTurn],
    llm: LLMClient,
    vector_store: ChromaVectorStore,
    settings: Settings,
) -> ChatResponse:
    """Answer one question about the session's material."""
    if session.status != SessionStatus.READY:
        raise SessionNotReadyError("Your material is not ready yet. Please add it first.")

    question = clean_message(message, settings)
    recent_history = shorten_history(history, settings)

    suspicious = find_injection_phrases(question)
    if suspicious:
        # The question is still answered: it is wrapped as data, so the phrase has no power.
        logger.warning("Session %s: chat question contains instruction-like text: %s", session.session_id, suspicious)

    query = build_search_query(question, recent_history)
    chunks = retrieve_chunks(session.session_id, query, llm, vector_store, settings.chat_context_chunks)
    draft = llm.generate_json(
        build_chat_prompt(question, recent_history, chunks),
        ChatDraft,
        build_system_instruction(session.grounding),
        temperature=settings.chat_temperature,
    )

    response = build_response(session, draft, {chunk.chunk_id: chunk for chunk in chunks})
    logger.info("Session %s: chat answered (basis=%s, %d source(s))", session.session_id, response.basis, len(response.sources))
    return response


def clean_message(message: str, settings: Settings) -> str:
    """The learner's question: not empty, not too long."""
    question = message.strip()
    if not question:
        raise InvalidInputError("Please type a question.", code="empty_message")
    if len(question) > settings.chat_max_message_chars:
        raise InvalidInputError(
            f"Please keep your question under {settings.chat_max_message_chars} characters.", code="message_too_long"
        )
    return question


def shorten_history(history: list[ChatTurn], settings: Settings) -> list[ChatTurn]:
    """Keep only the last few turns, each cut to a sane length (the browser could send anything)."""
    recent = history[-settings.chat_history_turns:]
    return [ChatTurn(role=turn.role, text=turn.text.strip()[: settings.chat_max_message_chars * 2]) for turn in recent]


def build_search_query(question: str, history: list[ChatTurn]) -> str:
    """Text used to search the material.

    A follow-up such as "why is that?" has no useful words by itself, so we add the learner's
    previous question. (Simple on purpose; the cost is that a sudden change of subject also
    retrieves a few chunks of the old subject.)
    """
    previous_questions = [turn.text for turn in history if turn.role == "user"]
    if previous_questions:
        return f"{previous_questions[-1]}\n{question}"
    return question


def build_response(session: Session, draft: ChatDraft, chunk_by_id: dict[str, RetrievedChunk]) -> ChatResponse:
    """Check the LLM's answer and decide where it comes from."""
    answer = draft.answer.strip()
    if not answer:
        raise LLMError("The tutor did not return an answer. Please try again.")

    # Only chunks that were really retrieved count as sources (the model can invent ids).
    cited = sorted((chunk_by_id[source] for source in set(draft.sources) if source in chunk_by_id), key=reading_order)
    source_labels = list(dict.fromkeys(chunk.page_or_section for chunk in cited))
    label = GROUNDING_LABELS[session.grounding]

    if session.grounding == Grounding.TOPIC_GENERATED:
        return ChatResponse(answer=answer, basis="general_knowledge", sources=source_labels, grounding_label=label)

    if not draft.found_in_material or not source_labels:
        return ChatResponse(answer=NOT_IN_MATERIAL_MESSAGE, basis="not_in_material", sources=[], grounding_label=label)
    return ChatResponse(answer=answer, basis="material", sources=source_labels, grounding_label=label)
