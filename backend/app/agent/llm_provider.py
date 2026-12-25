from typing import Optional
from langchain_core.language_models.chat_models import BaseChatModel

from app.config.settings import get_settings


def get_chat_model(temperature: float = 0.0) -> Optional[BaseChatModel]:
    """
    Return a configured LangChain chat model (Groq or OpenAI) if credentials are present,
    or None if no provider API key is configured.
    """
    settings = get_settings()
    provider = settings.LLM_PROVIDER.strip().lower()

    if provider == "groq" and settings.GROQ_API_KEY:
        from langchain_groq import ChatGroq

        return ChatGroq(
            api_key=settings.GROQ_API_KEY,
            model=settings.LLM_MODEL,
            temperature=temperature,
            max_tokens=1024,
        )

    if provider == "openai" and settings.OPENAI_API_KEY:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            model=settings.LLM_MODEL or "gpt-4o-mini",
            temperature=temperature,
        )

    # Fallback check if primary provider key is empty but the other is set
    if settings.GROQ_API_KEY:
        from langchain_groq import ChatGroq

        return ChatGroq(
            api_key=settings.GROQ_API_KEY,
            model=settings.LLM_MODEL or "openai/gpt-oss-120b",
            temperature=temperature,
        )

    if settings.OPENAI_API_KEY:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            model=settings.LLM_MODEL or "gpt-4o-mini",
            temperature=temperature,
        )

    return None
