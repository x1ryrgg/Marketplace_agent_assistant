from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class ConfigSettings(BaseSettings):
    DATABASE_URL: str
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding='utf-8',
        extra="ignore",
    )

config_settings = ConfigSettings()


class AgentSettings(BaseSettings):
    YANDEX_API_KEY: str
    YANDEX_FOLDER_ID: str
    DATABASE_LANGGRAPH_URL: str
    VECTOR_DB_URL: str
    REDIS_STREAMS_URL: str

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding='utf-8',
        extra="ignore",
    )


agent_settings = AgentSettings()


class SecuritySettings(BaseSettings):
    # JWT
    SECRET_KEY: str  # python -c "import secrets; print(secrets.token_hex(32))"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60      # Короткий срок
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7         # Долгий срок для обновления

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding='utf-8',
        extra="ignore",
    )

security_settings = SecuritySettings()
