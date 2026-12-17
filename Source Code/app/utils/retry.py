"""A tiny retry helper for flaky network calls (LLM, TTS)."""

import logging
import time
from typing import Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


def call_with_retry(
    func: Callable[[], T],
    max_retries: int,
    should_retry: Callable[[Exception], bool],
    base_delay_seconds: float = 2.0,
) -> T:
    """Call `func()`; if it fails with a retryable error, wait and try again.

    The wait doubles each time (2s, 4s, 8s...) - called "exponential backoff" -
    which is the polite way to handle rate limits.

    `max_retries=2` means: 1 first attempt + up to 2 retries = 3 attempts total.
    Errors that `should_retry` says are NOT retryable are raised immediately.
    """
    attempt = 0
    while True:
        try:
            return func()
        except Exception as exc:  # we re-raise below unless we decide to retry
            if attempt >= max_retries or not should_retry(exc):
                raise
            delay = base_delay_seconds * (2**attempt)
            attempt += 1
            logger.warning(
                "Call failed (%s). Retry %d/%d in %.1fs", exc, attempt, max_retries, delay
            )
            time.sleep(delay)
