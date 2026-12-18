import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")

DEV_SECRET_KEY = "dev-only-change-me-before-any-real-deployment-0000"
MIN_SECRET_KEY_LENGTH = 32


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "on"}


def _csv(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


def normalize_database_url(url: str) -> str:
    """Use the installed psycopg driver for plain Postgres URLs copied from providers."""
    value = (url or "").strip()
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg2://"):
        if value.startswith(prefix):
            return "postgresql+psycopg://" + value.split("://", 1)[1]
    return value


@dataclass(frozen=True)
class Settings:
    ENVIRONMENT: str = (os.getenv("ENVIRONMENT", "development").strip().lower() or "development")
    DATABASE_URL: str = normalize_database_url(os.getenv("DATABASE_URL", "sqlite:///./classpulse.db"))
    SECRET_KEY: str = os.getenv("SECRET_KEY", DEV_SECRET_KEY)
    JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "8"))
    # Serverless hosts (Vercel) need NullPool + no prepared statements for the Supabase pooler.
    SERVERLESS: bool = _bool("SERVERLESS", default=bool(os.getenv("VERCEL")))
    CRON_SECRET: str = os.getenv("CRON_SECRET", "")

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MAIN_MODEL: str = os.getenv("GROQ_MAIN_MODEL", "llama-3.3-70b-versatile")
    GROQ_FAST_MODEL: str = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
    EXA_API_KEY: str = os.getenv("EXA_API_KEY", "")
    APPROVED_DOMAINS: tuple[str, ...] = tuple(_csv("APPROVED_DOMAINS"))

    PASS_MARK: float = float(os.getenv("PASS_MARK", "50"))
    RISK_MODEL_PATH: str = os.getenv("RISK_MODEL_PATH", str(BACKEND_DIR / "models" / "risk_model.joblib"))
    # Optional HTTPS URL (e.g. Supabase Storage) used when RISK_MODEL_PATH is absent (serverless hosts)
    RISK_MODEL_URL: str = os.getenv("RISK_MODEL_URL", "")
    FRONTEND_DIST: str = os.getenv("FRONTEND_DIST") or str(REPO_DIR / "dist")

    CHAT_DAILY_LIMIT: int = int(os.getenv("CHAT_DAILY_LIMIT", "30"))
    CHAT_MAX_MESSAGE_LENGTH: int = int(os.getenv("CHAT_MAX_MESSAGE_LENGTH", "1000"))
    RETENTION_DAYS: int = int(os.getenv("RETENTION_DAYS", "365"))

    CORS_ORIGINS: tuple[str, ...] = tuple(_csv("CORS_ORIGINS"))
    DEMO_MODE: bool = _bool("DEMO_MODE")

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def ai_enabled(self) -> bool:
        return bool(self.GROQ_API_KEY)


def validate_production_settings(cfg: Settings) -> list[str]:
    """Return unsafe-configuration problems; empty when the config may start."""
    if not cfg.is_production:
        return []
    problems: list[str] = []
    if cfg.SECRET_KEY == DEV_SECRET_KEY or len(cfg.SECRET_KEY) < MIN_SECRET_KEY_LENGTH:
        problems.append(
            f"SECRET_KEY must be a random value of at least {MIN_SECRET_KEY_LENGTH} characters"
        )
    if cfg.DEMO_MODE:
        problems.append("DEMO_MODE must be 0 in production (sample passwords and consent)")
    if not cfg.DATABASE_URL.startswith("postgresql"):
        problems.append("DATABASE_URL must point to PostgreSQL in production")
    if "*" in cfg.CORS_ORIGINS:
        problems.append("CORS_ORIGINS must list explicit origins, not '*'")
    return problems


settings = Settings()
