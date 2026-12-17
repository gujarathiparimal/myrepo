"""Creates the LLM client that the rest of the app uses.

To support another provider (e.g. OpenAI): write a new class that implements
`LLMClient`, add a setting such as LLM_PROVIDER, and return it from here.
"""

from app.config import get_settings
from app.llm.base import LLMClient
from app.llm.gemini_client import GeminiClient

_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    """FastAPI dependency: returns the shared LLM client."""
    global _client
    if _client is None:
        _client = GeminiClient(get_settings())
    return _client
