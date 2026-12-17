"""FastAPI application entry point.

Run from the "Source Code" folder:
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs to try the API.
"""

import logging
import time

from fastapi import FastAPI, Request

from app.api import routes_chat, routes_ingest, routes_podcast, routes_quiz, routes_study
from app.config import get_settings
from app.core.errors import register_exception_handlers
from app.logging_config import setup_logging


logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build the FastAPI app (a function so tests can create fresh copies)."""
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title="Personalized Tutor API",
        description="Upload study material or enter a topic, then get a summary, podcast and quiz.",
        version="0.1.0",
    )
    register_exception_handlers(app)

    @app.middleware("http")
    async def log_each_request(request: Request, call_next):
        """Log every call with its status and duration. The path contains the session id."""
        if request.url.path == "/health":
            return await call_next(request)  # the web app checks this on every click; too noisy to log
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.error("%s %s -> crashed after %.0f ms", request.method, request.url.path, (time.perf_counter() - started) * 1000)
            raise  # the handler in core/errors.py turns it into a clean 500 response
        logger.info("%s %s -> %d in %.0f ms", request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
        return response

    app.include_router(routes_ingest.router, prefix="/api")
    app.include_router(routes_study.router, prefix="/api")
    app.include_router(routes_podcast.router, prefix="/api")
    app.include_router(routes_quiz.router, prefix="/api")
    app.include_router(routes_chat.router, prefix="/api")

    @app.get("/health", tags=["System"])
    def health() -> dict:
        """Simple check that the server is running."""
        return {"status": "ok"}

    return app


app = create_app()
