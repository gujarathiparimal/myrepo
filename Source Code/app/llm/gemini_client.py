"""Gemini implementation of the LLMClient interface (uses the `google-genai` SDK)."""

import logging
import time
from typing import Callable, TypeVar

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.config import Settings
from app.core.errors import LLMError, LLMNotConfiguredError
from app.llm.base import LLMClient
from app.utils.retry import call_with_retry

logger = logging.getLogger(__name__)

T = TypeVar("T")

# HTTP status codes worth retrying: rate limit (429) and temporary server trouble (5xx).
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

# How many extra attempts when the model answers with no text at all.
EMPTY_ANSWER_RETRIES = 2


def is_daily_quota_error(status_code: int | None, message: str) -> bool:
    """True when Google says the free DAILY limit is used up (the quota id contains "PerDay")."""
    return status_code == 429 and "PerDay" in message


def is_retryable(exc: Exception) -> bool:
    """Decide if a failed call is worth trying again."""
    if isinstance(exc, genai_errors.APIError):
        if is_daily_quota_error(exc.code, str(exc.message)):
            return False  # waiting a few seconds cannot fix a quota that resets tomorrow
        return exc.code in RETRYABLE_STATUS_CODES
    # Network hiccups and timeouts
    return isinstance(exc, (httpx.TransportError, TimeoutError))


class GeminiClient(LLMClient):
    """Talks to the Gemini API."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._client: genai.Client | None = None  # created on first use

    def _get_client(self) -> genai.Client:
        """Create the SDK client lazily, so the app can start without an API key.

        (Uploading a PDF does not need the LLM, so it should work even when
        the key is not set yet.)
        """
        if not self._settings.gemini_api_key:
            raise LLMNotConfiguredError(
                "The Gemini API key is not set. Add GEMINI_API_KEY to the .env file "
                "(see docs/setup-gemini-api-key.md)."
            )
        if self._client is None:
            self._client = genai.Client(
                api_key=self._settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=self._settings.llm_timeout_seconds * 1000),
            )
        return self._client

    def _run(self, label: str, model: str, call: Callable[[], T]) -> T:
        """Run one API call with retries, timing and friendly error messages.

        Every public method below goes through here, so retry, logging and error
        handling are written only once.
        """
        started = time.perf_counter()
        try:
            result = call_with_retry(
                call, max_retries=self._settings.llm_max_retries, should_retry=is_retryable
            )
        except genai_errors.APIError as exc:
            logger.error("Gemini %s failed with API error %s: %s", label, exc.code, exc.message)
            raise LLMError(friendly_api_error(exc.code, str(exc.message))) from exc
        except (httpx.TransportError, TimeoutError) as exc:
            logger.error("Gemini %s network error: %s", label, exc)
            raise LLMError("Could not reach the Gemini service. Check your internet connection.") from exc

        usage = getattr(result, "usage_metadata", None)
        logger.info(
            "LLM %s ok: model=%s latency=%.1fs prompt_tokens=%s output_tokens=%s",
            label,
            model,
            time.perf_counter() - started,
            getattr(usage, "prompt_token_count", "-"),
            getattr(usage, "candidates_token_count", "-"),
        )
        return result

    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.3,
        json_schema: type[BaseModel] | None = None,
    ) -> str:
        client = self._get_client()
        model = self._settings.chat_model

        # Gemini sometimes returns NO text for a perfectly good prompt (for example
        # finish_reason RECITATION: the answer looked too close to memorised text,
        # common for famous topics). Asking again almost always works, so we retry
        # with a slightly higher temperature, which changes the wording.
        for attempt in range(1 + EMPTY_ANSWER_RETRIES):
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=min(temperature + 0.3 * attempt, 1.0),
                # JSON mode: the model must answer in JSON that matches the schema.
                response_mime_type="application/json" if json_schema else None,
                response_schema=json_schema,
            )
            response = self._run(
                "generate",
                model,
                lambda config=config: client.models.generate_content(
                    model=model, contents=prompt, config=config
                ),
            )
            if response.text:
                return response.text
            logger.warning(
                "Empty answer from model (finish_reason=%s), attempt %d of %d",
                _finish_reason(response),
                attempt + 1,
                1 + EMPTY_ANSWER_RETRIES,
            )
        raise LLMError("The model returned no answer (it may have been blocked). Please try again.")

    def read_image_text(self, image_bytes: bytes, mime_type: str, instruction: str) -> str:
        client = self._get_client()
        image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        config = types.GenerateContentConfig(temperature=0.0)  # transcription must not be creative
        model = self._settings.vision_model
        response = self._run(
            "vision",
            model,
            lambda: client.models.generate_content(
                model=model, contents=[image_part, instruction], config=config
            ),
        )
        return _text_or_error(response)

    def embed_texts(self, texts: list[str], is_query: bool = False) -> list[list[float]]:
        client = self._get_client()
        model = self._settings.embedding_model
        config = types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
        )
        vectors: list[list[float]] = []
        batch_size = self._settings.embedding_batch_size
        # The API accepts many texts per request; we send them in batches.
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = self._run(
                "embed",
                model,
                lambda batch=batch: client.models.embed_content(model=model, contents=batch, config=config),
            )
            vectors.extend(list(item.values) for item in response.embeddings)
        if len(vectors) != len(texts):
            raise LLMError("The embedding service returned an unexpected result. Please try again.")
        return vectors


def _finish_reason(response) -> str:
    """Why the model stopped (for logs), e.g. STOP, RECITATION, SAFETY."""
    candidates = response.candidates or []
    return str(candidates[0].finish_reason) if candidates else "no candidates"


def _text_or_error(response) -> str:
    """Return the answer text, or raise if the model gave none."""
    # response.text is empty when the answer was blocked by safety filters.
    if not response.text:
        raise LLMError("The model returned no answer (it may have been blocked). Please try again.")
    return response.text


def friendly_api_error(status_code: int | None, message: str = "") -> str:
    """Translate an HTTP status from Gemini into a message for the learner."""
    if is_daily_quota_error(status_code, message):
        return "The free daily limit for this AI feature has been reached. Please try again tomorrow."
    if status_code == 429:
        return "The AI service is busy (rate limit reached). Please wait a minute and try again."
    if status_code in (401, 403):
        return "The Gemini API key was rejected. Check GEMINI_API_KEY in the .env file."
    if status_code == 404:
        return "A configured model was not found. Check the *_MODEL names in the .env file."
    if status_code == 400:
        return "The AI service rejected the request. Check GEMINI_API_KEY and the *_MODEL names in .env."
    return "The AI service had a problem. Please try again."
