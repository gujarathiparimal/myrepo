"""Small helpers for WAV audio, using only Python's built-in `wave` module.

WAV is the simplest audio format: a short header followed by raw samples.
Because it is so simple we can join clips together without any extra program (ffmpeg).
"""

import io
import wave


def pcm_to_wav(pcm: bytes, sample_rate: int, channels: int = 1, sample_width: int = 2) -> bytes:
    """Wrap raw samples ("PCM") in a WAV header so audio players understand them."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)  # 2 bytes = 16-bit audio
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm)
    return buffer.getvalue()


def stitch_wav_clips(clips: list[bytes], pause_ms: int) -> bytes:
    """Join WAV clips into one WAV, with a short silence between clips.

    All clips must have the same format (sample rate, channels, sample width);
    clips from one speech engine always do.
    """
    if not clips:
        raise ValueError("No audio clips to join.")

    output = io.BytesIO()
    with wave.open(output, "wb") as out_file:
        for index, clip in enumerate(clips):
            with wave.open(io.BytesIO(clip), "rb") as in_file:
                format_of_clip = (in_file.getnchannels(), in_file.getsampwidth(), in_file.getframerate())
                if index == 0:
                    out_file.setnchannels(format_of_clip[0])
                    out_file.setsampwidth(format_of_clip[1])
                    out_file.setframerate(format_of_clip[2])
                    first_format = format_of_clip
                elif format_of_clip != first_format:
                    raise ValueError("Audio clips have different formats and cannot be joined.")
                out_file.writeframes(in_file.readframes(in_file.getnframes()))

            if index < len(clips) - 1:  # silence goes BETWEEN clips, not after the last one
                silent_frames = int(first_format[2] * pause_ms / 1000)
                out_file.writeframes(b"\x00" * silent_frames * first_format[0] * first_format[1])
    return output.getvalue()


def wav_duration_seconds(wav_bytes: bytes) -> float:
    """Length of a WAV file in seconds."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
        return wav_file.getnframes() / wav_file.getframerate()
