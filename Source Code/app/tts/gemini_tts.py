"""Gemini text-to-speech: natural-sounding voices (US-09).

We send the conversation as ONE multi-speaker request: every part of the request is
one turn, labelled with its speaker, and each speaker is mapped to a voice. In testing,
a 14-turn script (about 70 seconds) came back from a single request in about 9 seconds.

Why not one request per turn? The free tier allows only a handful of speech requests
per day (10 for the main model), so a 14-request podcast could never fit.
"""

import logging
import re

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import Settings
from app.core.errors import LLMNotConfiguredError, SpeechError
from app.llm.gemini_client import friendly_api_error, is_retryable
from app.schemas.podcast import HOST_A, HOST_B, PodcastTurn
from app.tts.base import SpeechEngine
from app.utils.audio import pcm_to_wav, stitch_wav_clips
from app.utils.retry import call_with_retry

logger = logging.getLogger(__name__)

DEFAULT_SAMPLE_RATE = 24000  # Gemini speech is 24 kHz when the reply does not say otherwise
MAX_TURNS_PER_REQUEST = 20  # a longer script is split into several requests and joined


class GeminiSpeechEngine(SpeechEngine):
    """Calls a Gemini speech model."""

    name = "Gemini speech"

    def __init__(self, settings: Settings):
        self._settings = settings
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._settings.gemini_api_key:
            raise LLMNotConfiguredError("The Gemini API key is not set. Add GEMINI_API_KEY to the .env file.")
        if self._client is None:
            # Speech settings are only accepted by the "v1beta" version of the API.
            self._client = genai.Client(
                api_key=self._settings.gemini_api_key,
                http_options=types.HttpOptions(
                    api_version=self._settings.tts_api_version,
                    timeout=self._settings.llm_timeout_seconds * 1000,
                ),
            )
        return self._client

    def synthesize_podcast(self, turns: list[PodcastTurn]) -> bytes:
        batches = [turns[start : start + MAX_TURNS_PER_REQUEST] for start in range(0, len(turns), MAX_TURNS_PER_REQUEST)]
        clips = [self._synthesize_batch_with_one_retry(batch) for batch in batches]
        if len(clips) == 1:
            return clips[0]
        return stitch_wav_clips(clips, self._settings.podcast_pause_ms)

    def _synthesize_batch_with_one_retry(self, batch: list[PodcastTurn]) -> bytes:
        """Speech sometimes comes back empty; asking again once usually fixes it."""
        try:
            return self._synthesize_batch(batch)
        except SpeechError as first_error:
            logger.warning("Speech request failed (%s). Retrying once.", first_error.message)
            return self._synthesize_batch(batch)

    def _synthesize_batch(self, batch: list[PodcastTurn]) -> bytes:
        client = self._get_client()
        # One part per turn; `speech_metadata.speaker` tells the model who is talking.
        parts = [
            types.Part(text=turn.text, speech_metadata=types.SpeechMetadata(speaker=turn.speaker)) for turn in batch
        ]
        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],  # we want sound back, not text
            speech_config=types.SpeechConfig(
                language_code=self._settings.tts_language_code,  # "en-IN" = English as spoken in India
                multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                    speaker_voice_configs=[
                        _speaker_voice(HOST_A, self._settings.tts_voice_host_a),
                        _speaker_voice(HOST_B, self._settings.tts_voice_host_b),
                    ]
                )
            ),
        )
        try:
            response = call_with_retry(
                lambda: client.models.generate_content(
                    model=self._settings.tts_model,
                    contents=[types.Content(role="user", parts=parts)],
                    config=config,
                ),
                max_retries=self._settings.llm_max_retries,
                should_retry=is_retryable,
            )
        except genai_errors.APIError as exc:
            logger.error("Gemini speech failed with API error %s: %s", exc.code, str(exc.message)[:300])
            raise SpeechError(friendly_api_error(exc.code, str(exc.message))) from exc
        except (httpx.TransportError, TimeoutError) as exc:
            raise SpeechError("Could not reach the Gemini speech service.") from exc

        return _audio_from_response(response)


def _speaker_voice(speaker: str, voice_name: str) -> types.SpeakerVoiceConfig:
    """Connect a speaker name from the script to one of Gemini's prebuilt voices."""
    return types.SpeakerVoiceConfig(
        speaker=speaker,
        voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)),
    )


def _audio_from_response(response) -> bytes:
    """Pull the audio out of the reply and return it as WAV bytes.

    Depending on the model, the audio arrives either as a complete WAV file or as
    raw samples (mime type like "audio/L16;rate=24000"); we handle both.
    """
    try:
        inline_data = response.candidates[0].content.parts[0].inline_data
        audio, mime_type = inline_data.data, inline_data.mime_type or ""
    except (AttributeError, IndexError, TypeError) as exc:
        raise SpeechError("The speech service returned no audio.") from exc
    if not audio:
        raise SpeechError("The speech service returned no audio.")

    if audio[:4] == b"RIFF":  # already a WAV file
        return audio
    rate_match = re.search(r"rate=(\d+)", mime_type)
    sample_rate = int(rate_match.group(1)) if rate_match else DEFAULT_SAMPLE_RATE
    return pcm_to_wav(audio, sample_rate)
