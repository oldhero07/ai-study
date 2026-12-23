import logging
import time

from app.config import get_settings
from app.groq_pool import get_groq_pool

logger = logging.getLogger(__name__)


def transcribe_audio(audio_bytes: bytes, filename: str = "recording.webm") -> tuple[str, int]:
    """Transcribe audio bytes using Groq whisper-large-v3-turbo with key-pool failover."""
    settings = get_settings()
    pool = get_groq_pool()
    if pool.size == 0:
        raise RuntimeError("GROQ_API_KEY is not configured for STT.")

    t0 = time.perf_counter()
    transcription = pool.execute(
        lambda client: client.audio.transcriptions.create(
            file=(filename, audio_bytes),
            model=settings.stt_model,
            language="en",
            response_format="text",
        )
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    text = transcription.strip() if isinstance(transcription, str) else str(transcription).strip()
    logger.info("STT completed in %dms: %r", latency_ms, text[:120])
    return text, latency_ms
