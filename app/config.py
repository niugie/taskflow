from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TaskFlow API"
    debug: bool = False
    secret_key: str = "change-me-to-a-long-random-string"

    database_url: str = "postgresql://taskflow:taskflow@localhost:5432/taskflow"
    redis_url: str = "redis://localhost:6379/0"
    local_dev: bool = False

    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    cache_ttl_seconds: int = 300

    algorithm: str = "HS256"

    log_level: str = "INFO"
    log_file: str = ""


settings = Settings()
