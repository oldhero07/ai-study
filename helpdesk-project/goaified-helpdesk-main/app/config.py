from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    groq_api_key: str = ""
    groq_api_keys: str = ""

    database_url: str = "postgresql://helpdesk_app:app_pw_change_me@db:5432/helpdesk"
    mcp_database_url: str = "postgresql://helpdesk_mcp:mcp_pw_change_me@db:5432/helpdesk"
    ingest_database_url: str = "postgresql://helpdesk_ingest:ingest_pw_change_me@db:5432/helpdesk"
    session_secret: str = "goaified-demo-session-secret-change-me"

    llm_model: str = "openai/gpt-oss-120b"
    scope_model: str = "openai/gpt-oss-20b"
    guard_model: str = "meta-llama/llama-prompt-guard-2-86m"
    stt_model: str = "whisper-large-v3-turbo"
    tts_model: str = "canopylabs/orpheus-v1-english"
    tts_voice: str = "daniel"

    embedding_model: str = "BAAI/bge-small-en-v1.5"

    injection_threshold_inbound: float = 0.70
    injection_threshold_chunk: float = 0.50
    retrieval_min_score: float = 0.655
    max_tool_calls: int = 4
    max_graph_steps: int = 6
    max_wall_seconds: float = 20.0

    demo_default_employee: str = "E103"
    log_level: str = "INFO"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
