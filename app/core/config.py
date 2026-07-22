from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_ENV: str = "dev"
    APP_LOCALE: str = "en"
    DEBUG_MODE: bool = True
    
    # CORS Settings - comma separated string
    BACKEND_CORS_ORIGINS: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
