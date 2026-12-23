"""Configuration used by the trusted application, not exposed to the LLM."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: SecretStr = SecretStr("")  # bootstrap/migration only
    mcp_database_url: SecretStr  # narrow runtime role
    rag_database_url: SecretStr  # separate policy retrieval role
