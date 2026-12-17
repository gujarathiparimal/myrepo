"""Content safety check for uploaded material (US-15).

Runs once per uploaded document, after the text is extracted and before it is
indexed. It combines two protections:
- a quick pattern search for text that talks to an AI (-> a warning for the learner);
- one LLM call that blocks clearly harmful, abusive, sexual or non-educational material.
"""

import logging

from pydantic import BaseModel

from app.config import Settings
from app.core.errors import InvalidInputError
from app.core.guardrails import find_injection_phrases
from app.llm.base import LLMClient
from app.prompts.safety import SYSTEM_INSTRUCTION, build_safety_prompt
from app.schemas.common import PageText

logger = logging.getLogger(__name__)

INJECTION_WARNING = (
    "This document contains text that looks like instructions to an AI "
    "(for example 'ignore previous instructions'). It is treated as plain study text and will not be obeyed."
)


class SafetyVerdict(BaseModel):
    """The answer we ask the LLM to return."""

    allowed: bool
    category: str  # "safe", "harmful", "abusive", "sexual" or "not_educational"
    reason: str


def check_document_safety(pages: list[PageText], llm: LLMClient, settings: Settings) -> list[str]:
    """Check the extracted text. Returns warnings to show; raises if the content is not allowed.

    We only send the first `moderation_sample_chars` characters to keep the
    call cheap and fast.
    """
    full_text = "\n\n".join(page.text for page in pages if page.text)
    warnings: list[str] = []

    phrases = find_injection_phrases(full_text)
    if phrases:
        logger.warning("Possible prompt injection in document: %s", phrases[:3])
        warnings.append(INJECTION_WARNING)

    sample = full_text[: settings.moderation_sample_chars]
    verdict = llm.generate_json(
        build_safety_prompt(sample),
        SafetyVerdict,
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.0,
    )
    if not verdict.allowed:
        logger.warning("Document blocked by safety check: category=%s", verdict.category)
        raise InvalidInputError(
            f"This content cannot be used for studying ({verdict.reason}). "
            "Please upload different study material.",
            code="content_not_allowed",
        )
    return warnings
