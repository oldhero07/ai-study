import base64
import io
import logging
import re
import time
import wave

from app.config import get_settings
from app.groq_pool import get_groq_pool

logger = logging.getLogger(__name__)

MAX_ORPHEUS_CHARS = 190
MAX_CHUNKS = 4


def _chunk_for_orpheus(text: str, max_chars: int = MAX_ORPHEUS_CHARS, max_chunks: int = MAX_CHUNKS) -> list[str]:
    """Split text into <=190-char sentence-aligned chunks for Groq Orpheus's 200-char cap."""
    cleaned = re.sub(r"\[[^\]]+\]", "", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if not sent:
            continue
        if len(sent) > max_chars:
            # Hard-wrap an overly long single sentence on word boundaries
            words = sent.split(" ")
            for w in words:
                candidate = f"{current} {w}".strip() if current else w
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    if current:
                        chunks.append(current)
                    current = w[:max_chars]
        else:
            candidate = f"{current} {sent}".strip() if current else sent
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = sent
        if len(chunks) >= max_chunks:
            break

    if current and len(chunks) < max_chunks:
        chunks.append(current)
    return chunks


def _concat_wav_bytes(wav_blobs: list[bytes]) -> bytes:
    if len(wav_blobs) == 1:
        return wav_blobs[0]
    out_buf = io.BytesIO()
    nchannels = sampwidth = framerate = None
    frames: list[bytes] = []
    for blob in wav_blobs:
        with wave.open(io.BytesIO(blob), "rb") as wf:
            if nchannels is None:
                nchannels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                framerate = wf.getframerate()
            frames.append(wf.readframes(10_000_000))
    assert nchannels is not None and sampwidth is not None and framerate is not None
    with wave.open(out_buf, "wb") as out_wf:
        out_wf.setnchannels(nchannels)
        out_wf.setsampwidth(sampwidth)
        out_wf.setframerate(framerate)
        for f in frames:
            out_wf.writeframes(f)
    return out_buf.getvalue()


def synthesize_speech(text: str) -> tuple[str | None, int]:
    """Synthesize speech with Groq Orpheus (<=190-char chunks concatenated into one WAV); returns None on failure."""
    settings = get_settings()
    pool = get_groq_pool()
    chunks = _chunk_for_orpheus(text)
    if pool.size == 0 or not chunks:
        return None, 0

    t0 = time.perf_counter()
    try:
        wav_blobs: list[bytes] = []
        for chunk in chunks:
            response = pool.execute(
                lambda client, c=chunk: client.audio.speech.create(
                    model=settings.tts_model,
                    voice=settings.tts_voice,
                    input=c,
                    response_format="wav",
                )
            )
            wav_blobs.append(response.read())

        merged = _concat_wav_bytes(wav_blobs)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        b64 = base64.b64encode(merged).decode("ascii")
        logger.info("TTS completed in %dms (%d chunk(s), %d bytes)", latency_ms, len(wav_blobs), len(merged))
        return b64, latency_ms
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        logger.warning("TTS failed in %dms (browser speechSynthesis fallback will be used): %s", latency_ms, exc)
        return None, latency_ms
