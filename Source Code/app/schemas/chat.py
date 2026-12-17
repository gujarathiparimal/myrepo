"""Data shapes for the chat feature (US-22)."""

from typing import Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    """One earlier message of the conversation."""

    role: Literal["user", "assistant"]
    text: str


class ChatRequest(BaseModel):
    """A new question plus the conversation so far.

    The server does not remember chats: the browser sends the recent history each time.
    That keeps the backend simple and the history private to the current session.
    """

    message: str
    history: list[ChatTurn] = Field(default_factory=list, max_length=40)


class ChatDraft(BaseModel):
    """What we ask the LLM to return."""

    answer: str
    found_in_material: bool  # False if the material does not contain the answer
    sources: list[str]  # chunk ids that support the answer


# Where the answer comes from, so the screen can say so:
# - "material"          : found in the learner's document
# - "general_knowledge" : topic-only session, so the answer may use general knowledge (labelled)
# - "not_in_material"   : the document does not cover it; we say so instead of guessing
AnswerBasis = Literal["material", "general_knowledge", "not_in_material"]


class ChatResponse(BaseModel):
    answer: str
    basis: AnswerBasis
    sources: list[str]  # readable places, e.g. ["Page 2", "Section 1"]
    grounding_label: str
