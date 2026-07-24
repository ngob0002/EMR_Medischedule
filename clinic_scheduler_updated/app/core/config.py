import os


class Settings:
    PROJECT_NAME: str = "MediSchedule Suite"
    PROJECT_VERSION: str = "2.0.0"

    # Security & Compliance (PHIPA)
    # SECRET_KEY must be set in the environment for any non-dev deployment;
    # the fallback exists only so a fresh checkout boots.
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-only-change-me")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    SESSION_EXPIRE_MINUTES: int = int(os.getenv("SESSION_EXPIRE_MINUTES", "480"))  # 8h shift
    # Set COOKIE_SECURE=1 in production (HTTPS) so session cookies aren't sent over http.
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "0") == "1"

    # Audit Logging
    ENABLE_AUDIT_LOG: bool = True

    # Database — now actually honours DATABASE_URL from the environment/.env,
    # defaulting to local SQLite for dev.
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./clinic_suite_v2.db")


settings = Settings()
