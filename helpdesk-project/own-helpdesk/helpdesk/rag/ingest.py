"""Preview or embed and upsert the synthetic policy corpus into pgvector."""

import argparse
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from helpdesk.rag.chunks import PolicyChunk, load_policies

POLICY_DIR = Path(__file__).resolve().parents[2] / "data" / "policies"


class IngestSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = ""  # writable owner DSN is only needed for ingestion
    rag_database_url: SecretStr = SecretStr("")
    embedding_model: str = "BAAI/bge-small-en-v1.5"


def ingest(chunks: list[PolicyChunk], settings: IngestSettings) -> int:
    if not settings.database_url:
        raise ValueError("DATABASE_URL is required for policy ingestion.")
    import psycopg
    from fastembed import TextEmbedding
    from pgvector.psycopg import register_vector

    model = TextEmbedding(model_name=settings.embedding_model)
    vectors = list(model.passage_embed([chunk.embedding_text for chunk in chunks]))
    if len(vectors) != len(chunks) or any(v.shape != (384,) for v in vectors):
        raise ValueError("Expected one 384-dimensional vector per policy chunk")

    # A single transaction avoids a partial write if something goes wrong.
    # The stable chunk ID is our primary key, so reruns update rather than duplicate.
    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO policy_chunks
                    (chunk_id, document_id, section, content, embedding_model, embedding)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (chunk_id) DO UPDATE SET
                    document_id = EXCLUDED.document_id,
                    section = EXCLUDED.section,
                    content = EXCLUDED.content,
                    embedding_model = EXCLUDED.embedding_model,
                    embedding = EXCLUDED.embedding
                """,
                [
                    (chunk.chunk_id, chunk.document_id, chunk.section, chunk.content,
                     settings.embedding_model, vector)
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ],
            )
    return len(chunks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="Print chunks without loading a model or DB")
    args = parser.parse_args()
    chunks = load_policies(POLICY_DIR)
    if args.preview:
        for chunk in chunks:
            print(f"\n[{chunk.chunk_id}]\n{chunk.embedding_text}")
        print(f"\nLoaded {len(chunks)} chunks.")
    else:
        count = ingest(chunks, IngestSettings())
        print(f"Upserted {count} policy chunks into PostgreSQL.")


if __name__ == "__main__":
    main()
