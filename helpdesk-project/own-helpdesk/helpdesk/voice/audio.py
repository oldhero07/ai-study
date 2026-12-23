"""Bounded WAV input and output for the voice interface."""

import io
import wave

MAX_AUDIO_BYTES = 2 * 1024 * 1024
MAX_RECORDING_SECONDS = 30


def validate_wav(data: bytes, *, max_seconds: int = MAX_RECORDING_SECONDS) -> None:
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            rate, channels, width, frames = (
                wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()
            )
            if not (8000 <= rate <= 48000 and channels in (1, 2)
                    and width in (1, 2, 3, 4) and 0 < frames <= max_seconds * rate):
                raise ValueError("Invalid WAV format or duration.")
            if len(wav.readframes(frames)) != frames * channels * width:
                raise ValueError("Truncated WAV.")
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError("Expected a valid PCM WAV recording.") from exc


def pcm_to_wav(data: bytes, rate: int = 24000) -> bytes:
    if not data or len(data) % 2:
        raise ValueError("Invalid 16-bit PCM data.")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(data)
    return buffer.getvalue()
