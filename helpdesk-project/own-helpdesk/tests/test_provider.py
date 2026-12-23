from helpdesk.agent.provider import ModelSettings, get_chat_model
import pytest


def test_gemini_model_and_native_schema():
    settings = ModelSettings(_env_file=None, llm_provider="gemini", llm_model="")
    assert settings.model_name == "gemini-3.5-flash-lite"
    assert settings.structured_method == "json_schema"


def test_groq_remains_optional():
    settings = ModelSettings(_env_file=None, llm_provider="groq", llm_model="")
    assert settings.model_name == "openai/gpt-oss-20b"
    assert settings.structured_method == "function_calling"


def test_gemini_requires_key():
    settings = ModelSettings(_env_file=None, llm_provider="gemini", gemini_api_key="", google_api_key="")
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        get_chat_model(settings)
