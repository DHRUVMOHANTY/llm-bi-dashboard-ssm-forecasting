from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    postgres_url: str = "postgresql+asyncpg://aibi:aibi@postgres:5432/aibi_db"
    redis_url: str = "redis://redis:6379"
    transformer_url: str = "http://transformer:8001"
    forecasting_url: str = "http://forecasting:8002"
    upload_dir: str = "/app/uploads"
    max_upload_size_mb: int = 100

    @field_validator("postgres_url", mode="before")
    @classmethod
    def ensure_asyncpg(cls, v: str) -> str:
        if isinstance(v, str) and v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    model_config = {"env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
