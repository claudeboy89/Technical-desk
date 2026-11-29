from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Surebet Scanner"
    environment: str = "development"

    database_url: str = "postgresql+psycopg2://surebet:surebet@localhost:5432/surebet_scanner"
    redis_url: str = "redis://localhost:6379/0"

    secret_key: str = Field(default="change-me-in-production")
    access_token_expire_minutes: int = 60 * 24
    algorithm: str = "HS256"

    # Fernet key used to encrypt operator session secrets at rest.
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    credentials_encryption_key: str = Field(default="")

    default_bankroll_cop: float = 1_000_000.0

    # Hard safety switch. Real execution against operators stays disabled
    # until explicitly turned on per the project's phased rollout (Fase 7).
    real_execution_enabled: bool = False

    # Key for The Odds API (the-odds-api.com), used only by the radar
    # feature (app/connectors/radar) — international reference odds for
    # manual cross-checking, never a real Colombian operator's quote and
    # never fed into the surebet engine. Get one at the-odds-api.com.
    the_odds_api_key: str = Field(default="")

    # 5173 is `npm run dev` (Vite dev server); 4173 is `vite preview`, which
    # is what the frontend's Docker image actually serves on (see
    # docker-compose.yml) — both must be allowed for either workflow to work
    # without editing this file.
    cors_allow_origins: list[str] = ["http://localhost:5173", "http://localhost:4173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
