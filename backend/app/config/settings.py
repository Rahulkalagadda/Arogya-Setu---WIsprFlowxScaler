from functools import lru_cache
import os
import secrets
from typing import List, Optional
from urllib.parse import quote_plus
from pydantic_settings import BaseSettings

_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(32)
_WEAK_SECRET_VALUES = {"", "your-secret-key", "your-secret-key-replace-in-production", "changeme", "secret"}


class Settings(BaseSettings):
    # App Config
    APP_NAME: str = "SevaSetu Awaaz"
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = True
    ALLOWED_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8080,http://localhost:3000"
    )
    TRUSTED_PROXY_IPS: str = ""  # Comma-separated IPs allowed to supply X-Forwarded-For

    # DB Config (Local SQLite fallback is automatic in non-production dev when unset)
    DATABASE_URL: Optional[str] = None
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "sevasetu_awaaz"
    DB_USER: str = ""
    DB_PASSWORD: str = ""

    # Groq AI & Speech Config
    GROQ_API_KEY: str = ""
    AI_MODEL: str = "openai/gpt-oss-20b"

    # Session / CSRF signing key (never ships with a static hardcoded secret)
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Cookie security settings (auto-hardens when ENVIRONMENT=production)
    COOKIE_SECURE: Optional[bool] = None
    COOKIE_SAMESITE: str = "lax"  # lax for same-site, none (+ Secure) for cross-origin SPA+API

    # Shared Redis Cache / Rate Limiter Config
    REDIS_URL: Optional[str] = None

    # Indic AI Speech & Conversational Config (VEXYL-STT & Svara-TTS)
    VEXYL_STT_WS_URL: str = "ws://localhost:8002/ws"
    VEXYL_STT_REST_URL: str = "http://localhost:8002"
    SVARA_TTS_URL: Optional[str] = "http://localhost:8001/tts"
    VOICE_ENABLE_INDIC_AI: bool = True
    VOICE_FALLBACK_TO_GROQ: bool = True
    HF_TOKEN: Optional[str] = None

    # Medora 2.0 HMS Integration (credentials stay strictly server-side)
    MEDORA_API_BASE_URL: str = "https://medora-20-backend.vercel.app/api/v1"
    MEDORA_SERVICE_EMAIL: str = ""
    MEDORA_SERVICE_PASSWORD: str = ""
    MEDORA_ACCESS_TOKEN: Optional[str] = None
    MEDORA_TIMEOUT_SECONDS: float = 12.0
    MEDORA_DEMO_FALLBACK: bool = False  # Strictly explicit controlled demo mode only; never silent!

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() in ("production", "prod")

    def get_effective_secret_key(self) -> str:
        val = (self.SECRET_KEY or "").strip()
        if val in _WEAK_SECRET_VALUES:
            if self.is_production:
                raise RuntimeError(
                    "SECURITY ERROR: SECRET_KEY must be set to a strong secret in production."
                )
            return _DEV_EPHEMERAL_SECRET
        return val

    def get_cookie_secure(self) -> bool:
        if self.COOKIE_SECURE is not None:
            return bool(self.COOKIE_SECURE)
        return self.is_production

    def get_allowed_origins(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in (self.ALLOWED_ORIGINS or "").split(",") if o.strip()]
        if not self.is_production:
            for dev_origin in (
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:8080",
                "http://localhost:3000",
            ):
                if dev_origin not in origins:
                    origins.append(dev_origin)
        return origins

    def get_trusted_proxy_ips(self) -> set[str]:
        return {ip.strip() for ip in (self.TRUSTED_PROXY_IPS or "").split(",") if ip.strip()}

    def get_sqlalchemy_url(self) -> str:
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgres://"):
                return self.DATABASE_URL.replace("postgres://", "postgresql://", 1)
            return self.DATABASE_URL

        if self.DB_USER and self.DB_PASSWORD:
            safe_user = quote_plus(self.DB_USER)
            safe_password = quote_plus(self.DB_PASSWORD)
            return f"postgresql+psycopg2://{safe_user}:{safe_password}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

        if self.is_production:
            raise RuntimeError(
                "CONFIGURATION ERROR: DATABASE_URL must be explicitly set when ENVIRONMENT=production."
            )

        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        sqlite_path = os.path.join(backend_dir, "sevasetu_local.db")
        return f"sqlite:///{sqlite_path}"

    def validate_runtime_security(self) -> None:
        """Fail safely if required production configuration or secrets are missing."""
        self.get_effective_secret_key()
        if not self.is_production:
            return

        missing = []
        if not (self.GROQ_API_KEY or "").strip():
            missing.append("GROQ_API_KEY")
        if not (self.DATABASE_URL or (self.DB_USER and self.DB_PASSWORD)):
            missing.append("DATABASE_URL")
        origins = self.get_allowed_origins()
        if not origins or "*" in origins:
            missing.append("ALLOWED_ORIGINS (explicit production origins)")
        if missing:
            raise RuntimeError(
                "Missing required production configuration: " + ", ".join(missing)
            )

    class Config:
        env_file = (
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
            "backend/.env",
            ".env",
        )
        extra = "allow"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
