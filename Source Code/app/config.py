"""Central configuration for the whole application.

Every value that might change (model names, limits, paths, API keys) lives here
and is read from environment variables or the ".env" file. No other module
should hard-code these values - they ask for `get_settings()` instead.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The "Source Code" folder (one level above this "app" package).
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings.

    Pydantic reads each field from an environment variable with the same name
    (case-insensitive), e.g. the field `max_upload_mb` is set by MAX_UPLOAD_MB.
    If the variable is missing, the default below is used.
    """

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore variables in .env that we do not define here
    )

    # --- Gemini API ---
    gemini_api_key: str = ""
    chat_model: str = "gemini-3.5-flash-lite"
    vision_model: str = "gemini-3.5-flash-lite"  # reads text from images (OCR)
    embedding_model: str = "gemini-embedding-001"
    llm_timeout_seconds: int = 60
    llm_max_retries: int = 2

    # --- File validation ---
    max_upload_mb: int = 10
    # Comma separated, e.g. "pdf,png,jpg,jpeg" (kept as text so .env stays simple)
    allowed_extensions: str = "pdf,docx,png,jpg,jpeg"
    max_pdf_pages: int = 30
    min_chars_per_pdf_page: int = 30
    # Word files have no pages, so we limit the text length instead (about 30 pages of text).
    max_docx_chars: int = 100000
    docx_section_chars: int = 3000  # Word text is grouped into "sections" of about this size
    max_docx_unpacked_mb: int = 50  # a .docx is a zip file; refuse ones that unpack to something huge

    # --- Topic input ---
    min_topic_chars: int = 3
    max_topic_chars: int = 200
    topic_context_words: int = 450

    # --- OCR (vision model) ---
    ocr_render_scale: float = 2.0  # zoom used when turning a scanned PDF page into an image

    # --- Chunking, embeddings and retrieval ---
    chunk_size: int = 800  # characters per chunk
    chunk_overlap: int = 100  # characters shared between neighbouring chunks
    embedding_batch_size: int = 50  # texts sent to the embedding API per request
    retrieval_top_k: int = 6  # chunks returned for one search
    study_context_chunks: int = 12  # most chunks given to the LLM for the summary

    # --- Podcast script and audio ---
    podcast_turns: int = 14  # target number of speaker turns (about 2-3 minutes of audio)
    podcast_max_turn_chars: int = 500  # longer turns are shortened before text-to-speech
    podcast_pause_ms: int = 350  # silence between speaker turns
    tts_model: str = "gemini-3.8-flash-lite-tts"
    tts_api_version: str = "v1beta"  # speech settings are only accepted by the beta API
    tts_language_code: str = "en-IN"  # accent/language of the voices: English (India)
    tts_voice_host_a: str = "Puck"  # Host A = the curious learner
    tts_voice_host_b: str = "Kore"  # Host B = the tutor
    tts_fallback_enabled: bool = True  # use the offline Windows voices if Gemini speech fails
    offline_voice_host_a: int = 1  # position in the list of installed Windows voices
    offline_voice_host_b: int = 0

    # --- Quiz ---
    quiz_simple_count: int = 3
    quiz_medium_count: int = 3
    quiz_complex_count: int = 2
    marks_simple: int = 1
    marks_medium: int = 2
    marks_complex: int = 3

    # --- Chat ---
    chat_context_chunks: int = 5  # source chunks retrieved for each question
    chat_history_turns: int = 6  # how many earlier messages are sent along, to understand follow-ups
    chat_max_message_chars: int = 500  # longest question we accept
    chat_temperature: float = 0.3

    # --- Grading ---
    max_answer_chars: int = 1000  # longest answer we accept for one question
    grading_evidence_chunks: int = 3  # source chunks shown to the grader as evidence
    grading_temperature: float = 0.0  # 0 = the same answer gets the same verdict every time

    # --- Safety ---
    moderation_sample_chars: int = 4000  # how much document text the safety check reads

    # --- Earlier material ---
    recent_materials_limit: int = 10  # how many earlier materials the Add Content page lists

    # --- Storage and logging ---
    data_dir: Path = BASE_DIR / "data"
    log_level: str = "INFO"

    @property
    def max_upload_bytes(self) -> int:
        """Maximum upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024

    @property
    def allowed_extension_list(self) -> list[str]:
        """The allowed file extensions as a clean lower-case list."""
        return [ext.strip().lower() for ext in self.allowed_extensions.split(",") if ext.strip()]

    @property
    def chroma_dir(self) -> Path:
        """Folder where the Chroma vector database is stored."""
        return self.data_dir / "chroma"

    @property
    def audio_dir(self) -> Path:
        """Folder where generated podcast audio files are saved."""
        return self.data_dir / "audio"

    @property
    def sessions_dir(self) -> Path:
        """Folder where session JSON snapshots are saved."""
        return self.data_dir / "sessions"


@lru_cache
def get_settings() -> Settings:
    """Return the settings object (created once, then reused)."""
    return Settings()
