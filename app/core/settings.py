lazy from functools import lru_cache

lazy from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
    )

    API_VERSION: str = '0.8.3'
    API_BASE_URL: str = 'http://127.0.0.1:8000'
    DEBUG: bool
    CORS_ORIGINS: list[str] = ['http://localhost']

    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    SESSION_TTL_MINUTES: int = 20

    DATABASE_URL: str
    REDIS_URL: str = 'redis://localhost:6379'

    SWAP_V5_SHEET_URL: str
    VIABILIDADE_SHEET_URL: str
    ATENDENTES_SHEET_URL: str = ''

    GEOGRID_REPORTS_API_URL: str
    GEOGRID_API_KEY: str

    SMTP_HOST: str
    SMTP_PORT: int = 587
    SMTP_USER: str
    SMTP_PASSWORD: str
    EMAIL_FROM: str


@lru_cache
def get_settings():
    return Settings()
