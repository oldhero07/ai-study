from functools import lru_cache
from typing import Any

import psycopg
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector

from app.config import get_settings


@lru_cache(maxsize=1)
def _get_embedder() -> TextEmbedding:
    settings = get_settings()
    try:
        return TextEmbedding(model_name=settings.embedding_model, local_files_only=True)
    except Exception:
        return TextEmbedding(model_name=settings.embedding_model)


def search_policy_chunks(
    query: str,
    top_k: int = 4,
    min_score: float | None = None,
    db_url: str | None = None,
) -> list[dict[str, Any]]:
    settings = get_settings()
    threshold = settings.retrieval_min_score if min_score is None else min_score
    conn_url = db_url or settings.mcp_database_url
    k = max(1, min(int(top_k), 8))

    embedder = _get_embedder()
    query_vec = next(iter(embedder.embed([query]))).tolist()

    with psycopg.connect(conn_url) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    doc_id,
                    section,
                    section_title,
                    content,
                    1 - (embedding <=> %s::vector) AS score
                FROM policy_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (query_vec, query_vec, k),
            )
            rows = cur.fetchall()

    results: list[dict[str, Any]] = []
    for doc_id, section, section_title, content, score in rows:
        score_f = float(score)
        if score_f >= threshold:
            results.append(
                {
                    "doc_id": doc_id,
                    "section": section,
                    "section_title": section_title,
                    "snippet": content,
                    "score": round(score_f, 4),
                }
            )
    return results
