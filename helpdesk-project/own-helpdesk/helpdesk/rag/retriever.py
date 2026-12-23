"""Exact cosine retrieval over the locally embedded PostgreSQL policy chunks."""

import argparse
from dataclasses import dataclass
from math import isfinite

import psycopg
from fastembed import TextEmbedding
from pgvector.psycopg import register_vector

from helpdesk.rag.ingest import IngestSettings


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    document_id: str
    section: str
    content: str
    score: float


def validate_search(query: str, top_k: int) -> str:
    query = query.strip()
    if not query or len(query) > 4000:
        raise ValueError("Query must contain 1–4000 characters")
    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")
    return query


class PolicyRetriever:
    def __init__(self, settings: IngestSettings):
        self.settings = settings
        self.model = TextEmbedding(model_name=settings.embedding_model)

    def search(self, query: str, top_k: int = 3) -> list[RetrievalHit]:
        query = validate_search(query, top_k)
        query_vector = next(iter(self.model.query_embed(query)))
        if query_vector.shape != (384,) or not all(isfinite(float(v)) for v in query_vector):
            raise ValueError("Expected a finite 384-dimensional query vector")

        runtime_url = self.settings.rag_database_url.get_secret_value()
        if not runtime_url:
            raise ValueError("RAG_DATABASE_URL must be configured for read-only retrieval")
        with psycopg.connect(runtime_url) as conn:
            register_vector(conn)
            with conn.cursor() as cur:
                # <=> is cosine distance. Smaller distance means a closer match.
                # 1 - distance converts it to cosine similarity.
                cur.execute(
                    """
                    SELECT chunk_id, document_id, section, content,
                           1 - (embedding <=> %s) AS score
                    FROM policy_chunks
                    WHERE embedding_model = %s
                    ORDER BY embedding <=> %s, chunk_id
                    LIMIT %s
                    """,
                    (query_vector, self.settings.embedding_model, query_vector, top_k),
                )
                return [RetrievalHit(*row) for row in cur.fetchall()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()
    query = validate_search(args.query, args.top_k)
    retriever = PolicyRetriever(IngestSettings())
    for i, hit in enumerate(retriever.search(query, args.top_k), 1):
        print(f"\n{i}. [{hit.chunk_id}] — similarity={hit.score:.4f}\n{hit.content}")


if __name__ == "__main__":
    main()
