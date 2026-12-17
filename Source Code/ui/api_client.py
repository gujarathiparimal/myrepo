"""The UI's connection to the backend: one small function per API endpoint.

Every function either returns the data, or raises `ApiError` with a message that is
safe to show the learner. That way the screens never deal with HTTP details or stack traces.
"""

import requests

from ui import ui_config


class ApiError(Exception):
    """A problem talking to the backend. `message` is shown to the learner."""

    def __init__(self, message: str, code: str = "api_error"):
        super().__init__(message)
        self.message = message
        self.code = code


def _request(method: str, path: str, **kwargs) -> requests.Response:
    """Send a request to the backend and turn every kind of failure into an ApiError."""
    url = f"{ui_config.API_BASE_URL}{path}"
    try:
        response = requests.request(method, url, timeout=ui_config.API_TIMEOUT_SECONDS, **kwargs)
    except requests.ConnectionError as exc:
        raise ApiError(
            f"Cannot reach the tutor backend at {ui_config.API_BASE_URL}. "
            "Start it with:  uvicorn app.main:app",
            code="backend_unreachable",
        ) from exc
    except requests.Timeout as exc:
        raise ApiError("The request took too long. Please try again.", code="timeout") from exc

    if response.status_code >= 400:
        raise _error_from_response(response)
    return response


def _error_from_response(response: requests.Response) -> ApiError:
    """Read the backend's standard error shape: {"error": {"code": ..., "message": ...}}."""
    try:
        error = response.json()["error"]
        return ApiError(error["message"], code=error["code"])
    except (ValueError, KeyError, TypeError):
        return ApiError(f"The backend returned an unexpected error (HTTP {response.status_code}).")


def check_health() -> bool:
    """True if the backend answers."""
    try:
        _request("GET", "/health")
        return True
    except ApiError:
        return False


def ingest(file_name: str | None, file_bytes: bytes | None, mime_type: str | None, topic: str | None) -> dict:
    """Upload a file and/or a topic. Returns the session info."""
    files = {"file": (file_name, file_bytes, mime_type or "application/octet-stream")} if file_name else None
    data = {"topic": topic} if topic else None
    return _request("POST", "/api/ingest", files=files, data=data).json()


def list_materials() -> list[dict]:
    """The learner's earlier materials (newest first), for the "Earlier material" list."""
    return _request("GET", "/api/sessions").json()


def get_session(session_id: str) -> dict:
    """Session info of one earlier material (same shape as the ingest response)."""
    return _request("GET", f"/api/sessions/{session_id}").json()


def create_study_pack(session_id: str) -> dict:
    return _request("POST", f"/api/sessions/{session_id}/study-pack").json()


def create_podcast(session_id: str) -> dict:
    return _request("POST", f"/api/sessions/{session_id}/podcast").json()


def download_audio(audio_url: str) -> bytes:
    """Fetch the podcast WAV file. `audio_url` is the path the backend gave us."""
    return _request("GET", audio_url).content


def create_quiz(session_id: str) -> dict:
    return _request("POST", f"/api/sessions/{session_id}/quiz").json()


def ask_question(session_id: str, message: str, history: list[dict]) -> dict:
    """Ask the chat tutor a question. `history` is a list of {"role": ..., "text": ...}."""
    body = {"message": message, "history": history}
    return _request("POST", f"/api/sessions/{session_id}/chat", json=body).json()


def submit_quiz(session_id: str, answers: dict[str, str]) -> dict:
    """Send the learner's answers; the backend grades them and returns the results."""
    return _request("POST", f"/api/sessions/{session_id}/quiz/submit", json={"answers": answers}).json()
