"""The LLM interface.

All services talk to the language model ONLY through `LLMClient`. They never
import the Gemini SDK directly. Benefit: to switch to OpenAI later we write one
new class that implements the abstract methods - no service code changes.

Four abilities are needed:
- generate_text    : free text answer (optionally forced into a JSON shape)
- generate_json    : text answer parsed into a validated Pydantic object
- embed_texts      : turn texts into number lists (vectors) for search
- read_image_text  : read the text in an image (OCR with a vision model)
"""

import logging
from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.errors import LLMError

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMClient(ABC):
    """What every LLM provider class must be able to do."""

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.3,
        json_schema: type[BaseModel] | None = None,
    ) -> str:
        """Send a prompt and return the model's text answer.

        `system_instruction` sets the model's role and rules.
        `temperature` controls randomness: 0 = very consistent, 1 = more creative.
        `json_schema`: if given, the provider is told to answer in JSON that
        matches this Pydantic model.
        """

    @abstractmethod
    def embed_texts(self, texts: list[str], is_query: bool = False) -> list[list[float]]:
        """Return one embedding (list of floats) per text.

        `is_query=True` when embedding a search question, False when embedding
        document chunks - embedding models treat the two slightly differently.
        """

    @abstractmethod
    def read_image_text(self, image_bytes: bytes, mime_type: str, instruction: str) -> str:
        """Send an image plus an instruction to a vision model and return its text answer."""

    def generate_json(
        self,
        prompt: str,
        schema: type[SchemaT],
        system_instruction: str | None = None,
        temperature: float = 0.2,
    ) -> SchemaT:
        """Ask for JSON and return it as a validated `schema` object.

        LLMs sometimes return slightly broken JSON. If validation fails we ask
        the model ONCE to fix its own answer (a "repair retry"); if that also
        fails we raise a friendly error. Written once here, so it works for
        every provider.
        """
        raw_answer = self.generate_text(prompt, system_instruction, temperature, json_schema=schema)
        try:
            return schema.model_validate_json(_strip_code_fence(raw_answer))
        except ValidationError as first_error:
            logger.warning("LLM JSON was invalid, trying one repair: %s", first_error.errors()[:2])

        repair_prompt = (
            "Your previous answer was not valid JSON for the required format.\n"
            f"Previous answer:\n{raw_answer}\n\n"
            "Return ONLY corrected JSON that matches the required format. Original request:\n"
            f"{prompt}"
        )
        repaired = self.generate_text(repair_prompt, system_instruction, 0.0, json_schema=schema)
        try:
            return schema.model_validate_json(_strip_code_fence(repaired))
        except ValidationError as second_error:
            logger.error("LLM JSON still invalid after repair: %s", second_error.errors()[:2])
            raise LLMError(
                "The AI returned an answer in the wrong format. Please try again."
            ) from second_error


def _strip_code_fence(text: str) -> str:
    """Remove a ```json ... ``` wrapper if the model added one."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]  # drop the first line (```json)
        cleaned = cleaned.rsplit("```", 1)[0]
    return cleaned.strip()
