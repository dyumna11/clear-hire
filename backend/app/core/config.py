from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    GEMINI_API_KEY: str

    ENVIRONMENT: str = "development"
    SQLALCHEMY_ECHO: bool = False

    # Comma-separated explicit origins (wildcards are rejected).
    CORS_ORIGINS: str = (
        "https://clear-hire-pied.vercel.app,"
        "http://localhost:5173,"
        "http://127.0.0.1:5173"
    )

    # Demo account configuration (never uses a hardcoded default password).
    DEMO_LOGIN_ENABLED: bool = True
    DEMO_COMPANY_NAME: str = "ClearHire Demo"
    DEMO_RECRUITER_NAME: str = "Alice Bob"
    DEMO_RECRUITER_EMAIL: str = "alice@example.com"
    DEMO_RECRUITER_PASSWORD: str | None = None

    # Rate limiting configuration
    RATE_LIMIT_ENABLED: bool = True
    AUTH_RATE_LIMIT_PER_MINUTE: int = 10
    REGISTER_RATE_LIMIT_PER_MINUTE: int = 5
    DEMO_LOGIN_RATE_LIMIT_PER_MINUTE: int = 10
    AI_RATE_LIMIT_PER_MINUTE: int = 10
    EMAIL_RATE_LIMIT_PER_MINUTE: int = 20

    # Email / Brevo SMTP configuration (centrally managed; never exposed to frontend)
    EMAIL_PROVIDER: str = "smtp"
    SMTP_HOST: str = "smtp-relay.brevo.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAIL_FROM: str | None = None
    EMAIL_FROM_NAME: str = "ClearHire"
    FRONTEND_BASE_URL: str = "https://clear-hire-pied.vercel.app"
    BREVO_WEBHOOK_SECRET: str | None = None
    BULK_EMAIL_DELAY_SECONDS: float = 0.25
    BULK_EMAIL_MAX_RETRIES: int = 2

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def fix_database_url(cls, v: str) -> str:
        if v and v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+psycopg2://", 1)
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in {"production", "prod"}

    @property
    def cors_origins_list(self) -> list[str]:
        origins: list[str] = []
        for raw in self.CORS_ORIGINS.split(","):
            origin = raw.strip().rstrip("/")
            if not origin or origin == "*":
                continue
            origins.append(origin)
        return origins

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()