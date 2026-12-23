import hashlib
import logging
import re
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector

from app.config import get_settings

logger = logging.getLogger(__name__)

POLICIES_DIR = Path(__file__).resolve().parents[2] / "data" / "policies"

_HEADING_RE = re.compile(r"^(#{2,3})\s+([0-9]+(?:\.[0-9]+)?)\.?\s+(.+)$")
_META_RE = re.compile(r"Version:\s*([^\s|]+)\s*\|\s*Effective Date:\s*(\d{4}-\d{2}-\d{2})")


def _window_text(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= size:
        return [cleaned]
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + size, len(cleaned))
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def parse_policy_markdown(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw = path.read_text(encoding="utf-8")
    content_sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    doc_id = path.stem

    title = doc_id.replace("-", " ").title()
    version = "1.0"
    effective_date = date(2026, 1, 1)

    lines = raw.splitlines()
    for line in lines[:10]:
        if line.startswith("# "):
            title = line[2:].strip()
        m = _META_RE.search(line)
        if m:
            version = m.group(1)
            effective_date = date.fromisoformat(m.group(2))

    sections: list[tuple[str, str, list[str]]] = []
    current_sec = "0"
    current_title = "Overview"
    current_lines: list[str] = []

    for line in lines:
        hm = _HEADING_RE.match(line.strip())
        if hm:
            if current_lines and current_sec != "0":
                sections.append((current_sec, current_title, current_lines))
            current_sec = hm.group(2)
            current_title = hm.group(3).strip()
            current_lines = []
        else:
            if current_sec != "0":
                current_lines.append(line)

    if current_lines and current_sec != "0":
        sections.append((current_sec, current_title, current_lines))

    chunks: list[dict[str, Any]] = []
    chunk_index = 0
    for sec_id, sec_title, body_lines in sections:
        body = "\n".join(body_lines).strip()
        if not body:
            continue
        for window in _window_text(body, size=800, overlap=120):
            chunks.append(
                {
                    "doc_id": doc_id,
                    "section": sec_id,
                    "section_title": sec_title,
                    "chunk_index": chunk_index,
                    "content": f"{sec_title}\n{window}",
                }
            )
            chunk_index += 1

    meta = {
        "doc_id": doc_id,
        "title": title,
        "version": version,
        "effective_date": effective_date,
        "file_path": f"data/policies/{path.name}",
        "content_sha": content_sha,
    }
    return meta, chunks


def ingest_all(db_url: str | None = None, policies_dir: Path | None = None) -> dict[str, int]:
    settings = get_settings()
    conn_url = db_url or settings.ingest_database_url
    target_dir = policies_dir or POLICIES_DIR

    files = sorted(target_dir.glob("*.md"))
    if not files:
        logger.warning("No policy files found in %s", target_dir)
        return {"updated": 0, "skipped": 0, "chunks": 0}

    embedder: TextEmbedding | None = None
    updated = 0
    skipped = 0
    total_chunks = 0

    # Always warm/cache the embedding model on startup so MCP stdio never downloads on first query
    logger.info("Ensuring embedding model %s is cached ...", settings.embedding_model)
    embedder = TextEmbedding(model_name=settings.embedding_model)

    with psycopg.connect(conn_url) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            for path in files:
                meta, chunks = parse_policy_markdown(path)
                cur.execute(
                    "SELECT content_sha FROM policy_docs WHERE doc_id = %s",
                    (meta["doc_id"],),
                )
                row = cur.fetchone()
                if row and row[0] == meta["content_sha"]:
                    skipped += 1
                    continue

                texts = [c["content"] for c in chunks]
                vectors = list(embedder.embed(texts))

                cur.execute(
                    """
                    INSERT INTO policy_docs (doc_id, title, version, effective_date, file_path, content_sha)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (doc_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        version = EXCLUDED.version,
                        effective_date = EXCLUDED.effective_date,
                        file_path = EXCLUDED.file_path,
                        content_sha = EXCLUDED.content_sha
                    """,
                    (
                        meta["doc_id"],
                        meta["title"],
                        meta["version"],
                        meta["effective_date"],
                        meta["file_path"],
                        meta["content_sha"],
                    ),
                )
                cur.execute("DELETE FROM policy_chunks WHERE doc_id = %s", (meta["doc_id"],))

                for chunk, vec in zip(chunks, vectors):
                    cur.execute(
                        """
                        INSERT INTO policy_chunks (doc_id, section, section_title, chunk_index, content, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            chunk["doc_id"],
                            chunk["section"],
                            chunk["section_title"],
                            chunk["chunk_index"],
                            chunk["content"],
                            vec.tolist(),
                        ),
                    )
                    total_chunks += 1
                updated += 1
        conn.commit()

    logger.info("Ingest complete: updated=%d skipped=%d chunks=%d", updated, skipped, total_chunks)
    return {"updated": updated, "skipped": skipped, "chunks": total_chunks}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ingest_all()
