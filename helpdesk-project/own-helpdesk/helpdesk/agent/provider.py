"""Free-tier model configuration, shared by later agent nodes."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from langchain_groq import ChatGroq


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    groq_api_key: SecretStr = SecretStr("")
    llm_model: str = "openai/gpt-oss-20b"


def get_chat_model(settings: ModelSettings | None = None) -> ChatGroq:
    settings = settings or ModelSettings()
    if not settings.groq_api_key.get_secret_value().strip():
        raise ValueError("Set GROQ_API_KEY in the local .env file first.")
    return ChatGroq(
        model=settings.llm_model,
        api_key=settings.groq_api_key,
        temperature=0,
        timeout=20,
        max_retries=1,
    )
