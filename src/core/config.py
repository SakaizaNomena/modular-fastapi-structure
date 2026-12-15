from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "CO FARMA IB"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite+aiosqlite:///./database.db"

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE: int = 5 * 1024 * 1024

    AUTO_MIGRATE: bool = False

    @field_validator("UPLOAD_DIR")
    @classmethod
    def _validate_upload_dir(cls, value: str) -> str:
        return value.strip() or "uploads"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()