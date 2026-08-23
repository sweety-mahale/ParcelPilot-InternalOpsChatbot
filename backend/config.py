from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/parcelpilot"

    # Google Gemini
    google_api_key: str = ""

    # JWT
    secret_key: str = "dev-secret-change-in-production-min-32-chars"
    algorithm: str = "HS256"
    access_token_expire_hours: int = 24

    # Dataset reference time (from workbook README sheet)
    dataset_snapshot: str = "2026-08-16T11:00:00+05:30"

    # App
    environment: str = "development"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Paths
    data_dir: str = "/app/data"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
