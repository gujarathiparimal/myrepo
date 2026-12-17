"""Session store: remembers each learner's session.

Sessions live in memory (fast) and are also saved as JSON files under
data/sessions/ so they survive a page refresh or a server restart.
This is enough for a single-user MVP; a real product would use a database.
"""

import logging
import re
import uuid
from pathlib import Path

from app.core.errors import SessionNotFoundError
from app.schemas.session import Session

logger = logging.getLogger(__name__)

# Session ids are 32 hex characters. Checking this before touching the file
# system stops a crafted id like "../../x" from reading other files.
_VALID_ID = re.compile(r"^[0-9a-f]{32}$")


class SessionStore:
    """Create, load and save sessions."""

    def __init__(self, sessions_dir: Path):
        self._dir = sessions_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._sessions: dict[str, Session] = {}

    @staticmethod
    def new_session_id() -> str:
        return uuid.uuid4().hex

    def save(self, session: Session) -> None:
        """Keep the session in memory and write it to disk."""
        self._sessions[session.session_id] = session
        path = self._dir / f"{session.session_id}.json"
        path.write_text(session.model_dump_json(indent=2), encoding="utf-8")

    def get(self, session_id: str) -> Session:
        """Return a session or raise SessionNotFoundError."""
        if not _VALID_ID.match(session_id):
            raise SessionNotFoundError("Session not found. Please start again.")

        if session_id in self._sessions:
            return self._sessions[session_id]

        path = self._dir / f"{session_id}.json"
        if not path.exists():
            raise SessionNotFoundError("Session not found. Please start again.")
        session = Session.model_validate_json(path.read_text(encoding="utf-8"))
        self._sessions[session_id] = session
        return session

    def list_sessions(self) -> list[Session]:
        """Every saved session, newest first (used for "earlier material" on the Add Content page).

        Files that cannot be read are skipped, so one damaged file never breaks the list.
        """
        sessions = []
        for path in self._dir.glob("*.json"):
            try:
                sessions.append(self.get(path.stem))
            except (SessionNotFoundError, ValueError, OSError):  # ValueError covers invalid JSON content
                logger.warning("Skipping unreadable session file: %s", path.name)
        return sorted(sessions, key=lambda session: session.created_at, reverse=True)


# One shared store for the running app, created on first use.
_store: SessionStore | None = None


def get_session_store() -> SessionStore:
    """FastAPI dependency: returns the shared SessionStore."""
    global _store
    if _store is None:
        from app.config import get_settings  # imported here to avoid a circular import at load time

        _store = SessionStore(get_settings().sessions_dir)
    return _store
