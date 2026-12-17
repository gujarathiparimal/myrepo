"""Offline text-to-speech with the voices installed in Windows (fallback for US-09).

Less natural than Gemini, but needs no internet, no API key and has no rate limit,
so the podcast can still be produced when the online service is unavailable.
Each turn is spoken separately; the clips are then joined with a short pause.
"""

import logging
import subprocess
import sys
import tempfile
from pathlib import Path

from app.config import BASE_DIR, Settings
from app.core.errors import SpeechError
from app.schemas.podcast import HOST_A, HOST_B, PodcastTurn
from app.tts.base import SpeechEngine
from app.utils.audio import stitch_wav_clips

logger = logging.getLogger(__name__)

WORKER_TIMEOUT_SECONDS = 60


class OfflineSpeechEngine(SpeechEngine):
    """Speaks with Windows voices by running `offline_worker.py` in a separate process."""

    name = "Offline voices"

    def __init__(self, settings: Settings):
        self._pause_ms = settings.podcast_pause_ms
        self._voice_index = {HOST_A: settings.offline_voice_host_a, HOST_B: settings.offline_voice_host_b}

    def synthesize_podcast(self, turns: list[PodcastTurn]) -> bytes:
        clips = [self._speak_turn(turn) for turn in turns]
        return stitch_wav_clips(clips, self._pause_ms)

    def _speak_turn(self, turn: PodcastTurn) -> bytes:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "clip.wav"
            try:
                subprocess.run(
                    [sys.executable, "-m", "app.tts.offline_worker", str(self._voice_index[turn.speaker]), str(output_path)],
                    input=turn.text.encode("utf-8"),
                    cwd=BASE_DIR,  # so "app.tts.offline_worker" can be found
                    timeout=WORKER_TIMEOUT_SECONDS,
                    capture_output=True,
                    check=True,
                )
            except subprocess.TimeoutExpired as exc:
                raise SpeechError("The offline voice took too long and was stopped.") from exc
            except (subprocess.CalledProcessError, OSError) as exc:
                logger.error("Offline voice failed: %s", exc)
                raise SpeechError("The offline voice could not be started.") from exc

            if not output_path.exists() or output_path.stat().st_size == 0:
                raise SpeechError("The offline voice produced no audio.")
            return output_path.read_bytes()
