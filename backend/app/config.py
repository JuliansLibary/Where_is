from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AnyHttpUrl, field_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/where_is"
    )
    DATABASE_SYNC_URL: str = (
        "postgresql+psycopg2://postgres:postgres@localhost:5432/where_is"
    )

    # Security
    SECRET_KEY: str = "changeme-use-a-long-random-secret-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # API
    API_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "Where_is"
    VERSION: str = "1.0.0"
    DEBUG: bool = False

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    # Snapshot / media storage
    SNAPSHOTS_ENABLED: bool = False
    SNAPSHOT_RETENTION_DAYS: int = 7
    SNAPSHOTS_DIR: str = "/data/snapshots"

    # Observation freshness
    OBSERVATION_ACTIVE_THRESHOLD_SECONDS: int = 30

    # Embedding similarity
    EMBEDDING_SIMILARITY_THRESHOLD: float = 0.85
    EMBEDDING_DIM: int = 512

    # WebSocket
    WS_HEARTBEAT_INTERVAL: int = 30


settings = Settings()
