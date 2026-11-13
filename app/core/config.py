from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_ENV: str = "dev"
    APP_LOCALE: str = "en"
    DEBUG_MODE: bool = True
    
    # CORS Settings - comma separated string
    BACKEND_CORS_ORIGINS: str | None = None

    # Worker Settings
    WORKER_POLL_INTERVAL: int = 30 # in seconds
    WORKER_BACKEND: str = "local" # local, celery
    REDIS_URI: str | None = None

    # Generated report files, relative to the working directory (/app in docker) or absolute.
    # Must be a persistent volume in production, see docs/report_generation.md
    REPORT_STORAGE_DIR: str = "storage/reports"

    @property
    def cors_origins(self) -> list[str]:
        if not self.BACKEND_CORS_ORIGINS:
            return ["*"]
        return [origin.strip() for origin in self.BACKEND_CORS_ORIGINS.split(",") if origin.strip()]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
