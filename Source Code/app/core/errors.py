"""Custom errors and the code that turns them into clean JSON responses.

Why: services raise a meaningful error (e.g. FileTooLargeError); one handler
here converts it to the same JSON shape for every endpoint:

    {"error": {"code": "file_too_large", "message": "..."}}

so the UI never has to deal with stack traces.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for all errors we raise on purpose.

    `message` is safe to show to the learner. `code` is a short machine-readable
    label. `status_code` is the HTTP status returned to the caller.
    """

    status_code = 400
    code = "app_error"

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.message = message
        if code:  # allow a more specific code, e.g. InvalidInputError(code="empty_file")
            self.code = code


class InvalidInputError(AppError):
    """The learner's input (file or topic) is not acceptable."""

    status_code = 422
    code = "invalid_input"


class UnsupportedFileTypeError(AppError):
    status_code = 415
    code = "unsupported_file_type"


class FileTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"


class ExtractionError(AppError):
    """Text could not be read from the file."""

    status_code = 422
    code = "extraction_failed"


class SessionNotFoundError(AppError):
    status_code = 404
    code = "session_not_found"


class SessionNotReadyError(AppError):
    """The learner asked for a study pack/podcast/quiz before the material was indexed."""

    status_code = 409
    code = "session_not_ready"


class SpeechError(AppError):
    """Text-to-speech failed (service down, rate limit, no audio returned...)."""

    status_code = 502
    code = "speech_error"


class LLMNotConfiguredError(AppError):
    """The Gemini API key is missing."""

    status_code = 503
    code = "llm_not_configured"


class LLMError(AppError):
    """The language model call failed (timeout, rate limit, blocked, ...)."""

    status_code = 502
    code = "llm_error"


def _error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the handlers below to the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning("%s on %s: %s", exc.code, request.url.path, exc.message)
        return JSONResponse(status_code=exc.status_code, content=_error_body(exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def handle_bad_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI found a problem with the request shape (missing field, wrong type...).
        first = exc.errors()[0] if exc.errors() else {}
        message = f"Invalid request: {first.get('msg', 'please check your input')}."
        return JSONResponse(status_code=422, content=_error_body("invalid_request", message))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # Last safety net: log the details, but show the learner a generic message.
        logger.exception("Unexpected error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content=_error_body("internal_error", "Something went wrong on our side. Please try again."),
        )
