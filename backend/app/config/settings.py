from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Twiggy Genie"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/twiggy_genie"
    SECRET_KEY: str = "dev-secret-key-change-in-production-min-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    ALGORITHM: str = "HS256"

    LLM_PROVIDER: str = "groq"
    LLM_MODEL: str = "openai/gpt-oss-120b"
    GROQ_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    MCP_BASE_URL: str = "http://localhost:8000/mcp"

    DELIVERY_AVERAGE_SPEED_KMPH: float = 24.0
    DELIVERY_FIXED_OVERHEAD_MINUTES: float = 5.0
    ORDER_CONFIRMATION_TTL_MINUTES: int = 10
    ORDER_HIGH_VALUE_THRESHOLD: float = 2000.0
    DELIVERY_STEP_INTERVAL_SECONDS: int = 15

    CORS_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "https://twiggy-agent-1.onrender.com",
]


@lru_cache
def get_settings() -> Settings:
    return Settings()
