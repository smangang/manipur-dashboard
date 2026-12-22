from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent

DEFAULT_DISCLAIMER = (
    "This portal is not affiliated with the Government of Manipur. Data is compiled from "
    "publicly available official sources. Verify with the original source before acting."
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str = "postgresql://portal:portal@localhost:5432/portal"
    redis_url: str = "redis://localhost:6379/0"
    raw_storage_path: Path = REPO_DIR / "data" / "raw"
    raw_storage_backend: Literal["local", "s3", "minio"] = "local"
    user_agent: str = "ManipurPublicPortal/1.0 (+hello@somorjit.digital)"
    request_timeout_seconds: float = 30
    rate_limit_per_host_seconds: float = 2
    disclaimer_text: str = DEFAULT_DISCLAIMER
    source_registry_path: Path = REPO_DIR / "source_registry.yaml"

    @property
    def sqlalchemy_url(self) -> str:
        """DATABASE_URL with the psycopg 3 driver named explicitly."""
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


def get_settings() -> Settings:
    return Settings()
