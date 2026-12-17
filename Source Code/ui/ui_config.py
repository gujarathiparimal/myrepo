"""Settings for the Streamlit UI.

The UI is a separate program from the backend, so it has its own tiny config.
Values come from environment variables or the same ".env" file the backend uses.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # the "Source Code" folder
load_dotenv(BASE_DIR / ".env")

# Where the FastAPI backend is running.
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

# Podcast creation takes about a minute, so the UI waits longer than a normal web request.
API_TIMEOUT_SECONDS = int(os.getenv("API_TIMEOUT_SECONDS", "240"))

# Limits shown in the UI (the backend enforces its own limits too).
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
MAX_TOPIC_CHARS = int(os.getenv("MAX_TOPIC_CHARS", "200"))
MAX_ANSWER_CHARS = int(os.getenv("MAX_ANSWER_CHARS", "1000"))
MAX_BLANK_CHARS = int(os.getenv("MAX_BLANK_CHARS", "50"))  # a blank is one word or number
MAX_CHAT_CHARS =int(os.getenv("CHAT_MAX_MESSAGE_CHARS", "500"))
CHAT_HISTORY_TURNS = int(os.getenv("CHAT_HISTORY_TURNS", "6"))  # earlier messages sent with a new question
