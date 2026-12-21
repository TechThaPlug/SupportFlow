
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "SupportFlow"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False

    database_user: str = "supportflow_user"
    database_password: str
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "supportflow"

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)

    attachment_storage_path: Path = Path("storage/attachments")
    max_attachment_size_bytes: int = Field(
        default=5 * 1024 * 1024,
        gt=0,
    )

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.database_user,
            password=self.database_password,
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
