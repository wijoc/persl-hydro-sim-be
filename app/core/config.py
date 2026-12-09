from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_ENV: str = "dev"
    APP_LOCALE: str = "en"
    DEBUG_MODE: bool = True
    # Version of the calculation code, stored on each simulation and its run history
    SYSTEM_VERSION: str = "0.0.1"

    # CORS Settings - comma separated string
    BACKEND_CORS_ORIGINS: str | None = None

    # Worker Settings
    WORKER_POLL_INTERVAL: int = 30 # in seconds
    WORKER_BACKEND: str = "local" # local, celery
    REDIS_URI: str | None = None

    # Generated report files, relative to the working directory (/app in docker) or absolute.
    # Must be a persistent volume in production, see docs/report_generation.md
    REPORT_STORAGE_DIR: str = "storage/reports"
    # Profile pictures, served at /storage/pictures. Persistent like REPORT_STORAGE_DIR
    PICTURE_STORAGE_DIR: str = "storage/pictures"

    # Auth. No default on purpose: the app refuses to start without a signing key.
    # Generate one with: python -c "import secrets; print(secrets.token_urlsafe(64))"
    JWT_SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    # Renewed on every refresh, so this is how long a user may stay inactive before logging in again
    REFRESH_TOKEN_EXPIRE_DAYS: int = 3

    # Password reset : the link in the email is FRONTEND_PASSWORD_RESET_URL?token=..., a page of the frontend
    FRONTEND_PASSWORD_RESET_URL: str = "http://localhost:5173/reset-password"
    # Login page of the frontend, linked from the "account created" email
    FRONTEND_LOGIN_URL: str = "http://localhost:5173/login"

    # SMTP (Gmail: smtp.gmail.com, port 587 with STARTTLS, an App Password from https://myaccount.google.com/apppasswords).
    # Without SMTP_USERNAME, emails are written to the log instead of sent (local development).
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None # defaults to SMTP_USERNAME
    SMTP_FROM_NAME: str = "Hydro Simulation"

    # Seeders. Read here (from .env) instead of os.getenv, so a value added to .env works without recreating the container
    SEED_SUPERADMIN_USERNAME: str = "superadmin"
    SEED_SUPERADMIN_EMAIL: str = "superadmin@example.com"
    SEED_SUPERADMIN_PASSWORD: str | None = None # generated and printed once when empty
    SEED_USER_PASSWORD: str = "password123" # development accounts of user_seeder

    @property
    def cors_origins(self) -> list[str]:
        if not self.BACKEND_CORS_ORIGINS:
            return ["*"]
        # The browser's Origin header never ends with "/", and origins are compared exactly
        origins = (origin.strip().rstrip("/") for origin in self.BACKEND_CORS_ORIGINS.split(","))
        return [origin for origin in origins if origin]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
