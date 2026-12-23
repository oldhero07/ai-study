"""Configurable free-tier provider; Gemini for text, Groq optional."""

from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_provider: Literal["gemini", "groq"] = "gemini"
    gemini_api_key: SecretStr = SecretStr("")
    google_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    llm_model: str = ""

    @property
    def model_name(self) -> str:
        return self.llm_model or (
            "gemini-3.5-flash-lite" if self.llm_provider == "gemini" else "openai/gpt-oss-20b"
        )

    @property
    def structured_method(self) -> str:
        return "json_schema" if self.llm_provider == "gemini" else "function_calling"


def get_chat_model(settings: ModelSettings | None = None) -> BaseChatModel:
    settings = settings or ModelSettings()
    if settings.llm_provider == "gemini":
        key = settings.gemini_api_key.get_secret_value().strip() or settings.google_api_key.get_secret_value().strip()
        if not key:
            raise ValueError("Set GEMINI_API_KEY in the local .env file first.")
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.model_name,
            api_key=key,
            vertexai=False,
            temperature=0,
            timeout=30,
            max_retries=1,
        )

    if not settings.groq_api_key.get_secret_value().strip():
        raise ValueError("Set GROQ_API_KEY in the local .env file first.")
    from langchain_groq import ChatGroq

    return ChatGroq(
        model=settings.model_name,
        api_key=settings.groq_api_key,
        temperature=0,
        timeout=20,
        max_retries=1,
    )
