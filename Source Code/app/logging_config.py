"""Logging setup. Call `setup_logging()` once when the app starts.

Every module then does `logger = logging.getLogger(__name__)` and writes
messages such as `logger.info("Indexed %d chunks", count)`.
We include the session id in messages so one learner's journey can be traced.
"""

import logging


def setup_logging(level: str = "INFO") -> None:
    """Configure the root logger with a readable, consistent format."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        force=True,  # replace any handlers set earlier (e.g. by uvicorn --reload)
    )
