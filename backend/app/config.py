"""
config.py — Application Configuration
======================================
Defines configuration classes for every deployment environment.
Settings are loaded from environment variables (populated by a .env file
via python-dotenv in the application factory).

Hierarchy:
    Config          (shared base)
    ├── DevelopmentConfig
    ├── TestingConfig
    └── ProductionConfig

Usage::

    from app.config import config_by_name
    app.config.from_object(config_by_name["production"])
"""

from __future__ import annotations

import logging
import os
from datetime import timedelta
from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _env(key: str, default: Optional[str] = None) -> Optional[str]:
    """Return an environment variable value, stripping surrounding whitespace."""
    value = os.environ.get(key, default)
    return value.strip() if isinstance(value, str) else value


def _env_bool(key: str, default: bool = False) -> bool:
    """Coerce an environment variable to bool.

    Truthy strings: '1', 'true', 'yes', 'on'  (case-insensitive).
    """
    val = _env(key, str(default)).lower()
    return val in {"1", "true", "yes", "on"}


def _env_int(key: str, default: int = 0) -> int:
    """Coerce an environment variable to int."""
    try:
        return int(_env(key, str(default)))
    except (TypeError, ValueError):
        return default


def _build_db_uri() -> str:
    """Construct the MySQL DSN from individual DB_* environment variables.

    Falls back to DATABASE_URL if that variable is set.
    """
    if database_url := _env("DATABASE_URL"):
        return database_url
    user = _env("DB_USER", "pcarp_user")
    password = _env("DB_PASSWORD", "pcarp_password")
    host = _env("DB_HOST", "localhost")
    port = _env("DB_PORT", "3306")
    name = _env("DB_NAME", "pcarp_db")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


def _build_redis_uri() -> str:
    """Construct the Redis DSN from individual REDIS_* environment variables.

    Falls back to REDIS_URL if that variable is set.
    """
    if redis_url := _env("REDIS_URL"):
        return redis_url
    password = _env("REDIS_PASSWORD", "")
    host = _env("REDIS_HOST", "localhost")
    port = _env("REDIS_PORT", "6379")
    db = _env("REDIS_DB", "0")
    auth = f":{password}@" if password else ""
    return f"redis://{auth}{host}:{port}/{db}"


# ---------------------------------------------------------------------------
# Base Configuration
# ---------------------------------------------------------------------------

class Config:
    """Base configuration — shared across all environments.

    All settings are loaded from environment variables.  Sensitive defaults
    raise errors in production (see ProductionConfig).
    """

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    APP_NAME: str = _env("APP_NAME", "Privacy Compliance & Risk Assessment Platform")
    APP_VERSION: str = _env("APP_VERSION", "1.0.0")

    SECRET_KEY: str = _env("SECRET_KEY", "dev-insecure-secret-key-replace-me")
    TESTING: bool = False
    DEBUG: bool = False

    # ------------------------------------------------------------------
    # Database — SQLAlchemy
    # ------------------------------------------------------------------
    SQLALCHEMY_DATABASE_URI: str = _build_db_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: Dict[str, Any] = {
        "pool_size": _env_int("DB_POOL_SIZE", 10),
        "max_overflow": _env_int("DB_MAX_OVERFLOW", 20),
        "pool_timeout": _env_int("DB_POOL_TIMEOUT", 30),
        "pool_recycle": _env_int("DB_POOL_RECYCLE", 1800),
        "pool_pre_ping": True,
        "echo": False,
    }

    # ------------------------------------------------------------------
    # JWT Authentication
    # ------------------------------------------------------------------
    JWT_SECRET_KEY: str = _env("JWT_SECRET_KEY", "dev-insecure-jwt-key-replace-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        seconds=_env_int("JWT_ACCESS_TOKEN_EXPIRES", 900)
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        seconds=_env_int("JWT_REFRESH_TOKEN_EXPIRES", 2_592_000)
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_TOKEN_LOCATION: list = ["headers"]
    JWT_HEADER_NAME: str = "Authorization"
    JWT_HEADER_TYPE: str = "Bearer"
    JWT_BLACKLIST_ENABLED: bool = True
    JWT_BLACKLIST_TOKEN_CHECKS: list = ["access", "refresh"]

    # ------------------------------------------------------------------
    # Redis
    # ------------------------------------------------------------------
    REDIS_URL: str = _build_redis_uri()
    REDIS_HOST: str = _env("REDIS_HOST", "localhost")
    REDIS_PORT: int = _env_int("REDIS_PORT", 6379)
    REDIS_PASSWORD: Optional[str] = _env("REDIS_PASSWORD") or None
    REDIS_DB: int = _env_int("REDIS_DB", 0)
    REDIS_SOCKET_TIMEOUT: int = _env_int("REDIS_SOCKET_TIMEOUT", 5)
    REDIS_SOCKET_CONNECT_TIMEOUT: int = _env_int("REDIS_SOCKET_CONNECT_TIMEOUT", 5)

    # ------------------------------------------------------------------
    # Celery
    # ------------------------------------------------------------------
    CELERY_BROKER_URL: str = _env(
        "CELERY_BROKER_URL", "redis://localhost:6379/1"
    )
    CELERY_RESULT_BACKEND: str = _env(
        "CELERY_RESULT_BACKEND", "redis://localhost:6379/2"
    )
    CELERY_TASK_SERIALIZER: str = _env("CELERY_TASK_SERIALIZER", "json")
    CELERY_RESULT_SERIALIZER: str = _env("CELERY_RESULT_SERIALIZER", "json")
    CELERY_ACCEPT_CONTENT: list = ["json"]
    CELERY_TIMEZONE: str = _env("CELERY_TIMEZONE", "UTC")
    CELERY_ENABLE_UTC: bool = True
    CELERY_TASK_TRACK_STARTED: bool = True
    CELERY_TASK_ACKS_LATE: bool = True

    # ------------------------------------------------------------------
    # Caching (Flask-Caching backed by Redis)
    # ------------------------------------------------------------------
    CACHE_TYPE: str = "RedisCache"
    CACHE_REDIS_URL: str = _build_redis_uri()
    CACHE_DEFAULT_TIMEOUT: int = 300
    CACHE_KEY_PREFIX: str = "pcarp:cache:"

    # ------------------------------------------------------------------
    # AWS / S3 / SES
    # ------------------------------------------------------------------
    AWS_ACCESS_KEY_ID: Optional[str] = _env("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY: Optional[str] = _env("AWS_SECRET_ACCESS_KEY")
    AWS_REGION: str = _env("AWS_REGION", "us-east-1")
    AWS_S3_BUCKET: str = _env("AWS_S3_BUCKET", "pcarp-documents-dev")
    AWS_S3_PRESIGNED_URL_EXPIRY: int = _env_int("AWS_S3_PRESIGNED_URL_EXPIRY", 3600)
    AWS_SES_REGION: str = _env("AWS_SES_REGION", "us-east-1")

    # ------------------------------------------------------------------
    # Email — Flask-Mail
    # ------------------------------------------------------------------
    MAIL_SERVER: str = _env("MAIL_SERVER", "localhost")
    MAIL_PORT: int = _env_int("MAIL_PORT", 587)
    MAIL_USE_TLS: bool = _env_bool("MAIL_USE_TLS", True)
    MAIL_USE_SSL: bool = _env_bool("MAIL_USE_SSL", False)
    MAIL_USERNAME: Optional[str] = _env("MAIL_USERNAME")
    MAIL_PASSWORD: Optional[str] = _env("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER: str = _env(
        "MAIL_DEFAULT_SENDER", "noreply@pcarp.example.com"
    )
    MAIL_MAX_EMAILS: int = _env_int("MAIL_MAX_EMAILS", 50)
    MAIL_SUPPRESS_SEND: bool = _env_bool("MAIL_SUPPRESS_SEND", False)

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    CORS_ORIGINS: list = [
        o.strip()
        for o in _env("CORS_ORIGINS", "http://localhost:3000").split(",")
        if o.strip()
    ]
    CORS_SUPPORTS_CREDENTIALS: bool = True
    CORS_MAX_AGE: int = 600

    # ------------------------------------------------------------------
    # Rate Limiting — Flask-Limiter
    # ------------------------------------------------------------------
    RATELIMIT_STORAGE_URL: str = _env(
        "RATELIMIT_STORAGE_URL", "redis://localhost:6379/3"
    )
    RATELIMIT_DEFAULT: str = _env("RATELIMIT_DEFAULT", "200 per day;50 per hour")
    RATELIMIT_LOGIN: str = _env("RATELIMIT_LOGIN", "5 per minute")
    RATELIMIT_HEADERS_ENABLED: bool = True
    RATELIMIT_STRATEGY: str = "fixed-window"

    # ------------------------------------------------------------------
    # Encryption
    # ------------------------------------------------------------------
    ENCRYPTION_KEY: str = _env(
        "ENCRYPTION_KEY",
        "bXlfc3VwZXJfc2VjcmV0XzMyX2J5dGVfa2V5X2hlcmUhISE=",
    )

    # ------------------------------------------------------------------
    # Monitoring — Prometheus
    # ------------------------------------------------------------------
    PROMETHEUS_METRICS_ENABLED: bool = _env_bool("PROMETHEUS_METRICS_ENABLED", True)
    PROMETHEUS_METRICS_PATH: str = _env("PROMETHEUS_METRICS_PATH", "/metrics")

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    LOG_LEVEL: str = _env("LOG_LEVEL", "INFO")
    LOG_FORMAT: str = _env("LOG_FORMAT", "plain")   # 'json' | 'plain'
    LOG_FILE: Optional[str] = _env("LOG_FILE")
    LOG_MAX_BYTES: int = _env_int("LOG_MAX_BYTES", 10_485_760)   # 10 MB
    LOG_BACKUP_COUNT: int = _env_int("LOG_BACKUP_COUNT", 5)

    # ------------------------------------------------------------------
    # Compliance / Data Governance
    # ------------------------------------------------------------------
    DATA_RETENTION_YEARS: int = _env_int("DATA_RETENTION_YEARS", 7)
    SESSION_TIMEOUT_MINUTES: int = _env_int("SESSION_TIMEOUT_MINUTES", 30)
    MFA_ISSUER_NAME: str = _env("MFA_ISSUER_NAME", "PCARP")
    PASSWORD_MIN_LENGTH: int = _env_int("PASSWORD_MIN_LENGTH", 12)
    PASSWORD_REQUIRE_SPECIAL: bool = _env_bool("PASSWORD_REQUIRE_SPECIAL", True)
    PASSWORD_HISTORY_COUNT: int = _env_int("PASSWORD_HISTORY_COUNT", 5)

    # ------------------------------------------------------------------
    # Feature Flags
    # ------------------------------------------------------------------
    SEED_DATA: bool = _env_bool("SEED_DATA", False)
    ENABLE_SWAGGER: bool = _env_bool("ENABLE_SWAGGER", True)

    # ------------------------------------------------------------------
    # Session (server-side via Redis)
    # ------------------------------------------------------------------
    SESSION_TYPE: str = "redis"
    SESSION_PERMANENT: bool = False
    SESSION_USE_SIGNER: bool = True
    SESSION_KEY_PREFIX: str = "pcarp:session:"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=_env_int("SESSION_TIMEOUT_MINUTES", 30))


# ---------------------------------------------------------------------------
# Environment-specific Configurations
# ---------------------------------------------------------------------------

class DevelopmentConfig(Config):
    """Development configuration.

    - Debug mode enabled.
    - SQLAlchemy echo for query inspection.
    - In-memory simple cache available as fallback.
    - Email sending suppressed by default.
    """

    DEBUG: bool = True
    TESTING: bool = False

    SQLALCHEMY_ENGINE_OPTIONS: Dict[str, Any] = {
        **Config.SQLALCHEMY_ENGINE_OPTIONS,
        "pool_size": 5,
        "max_overflow": 5,
        "echo": _env_bool("SQLALCHEMY_ECHO", False),
    }

    # Relax rate limits during development
    RATELIMIT_DEFAULT: str = "10000 per day;5000 per hour"
    RATELIMIT_LOGIN: str = "100 per minute"

    # Email — suppress in dev unless explicitly enabled
    MAIL_SUPPRESS_SEND: bool = _env_bool("MAIL_SUPPRESS_SEND", True)

    LOG_LEVEL: str = _env("LOG_LEVEL", "DEBUG")

    # Shorter token lifetimes are less useful during dev; extend slightly
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)


class TestingConfig(Config):
    """Testing configuration.

    Uses SQLite in-memory for speed.  All external services are mocked
    or disabled.
    """

    TESTING: bool = True
    DEBUG: bool = True

    # Use an in-memory SQLite DB for unit tests
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS: Dict[str, Any] = {
        # SQLite + StaticPool does not support pool_size / max_overflow
        "connect_args": {"check_same_thread": False},
        "echo": False,
    }


    # Disable CSRF / rate limiting in tests
    WTF_CSRF_ENABLED: bool = False
    RATELIMIT_ENABLED: bool = False

    # Simple in-process cache so no Redis needed
    CACHE_TYPE: str = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT: int = 60

    # Do not send emails during tests
    MAIL_SUPPRESS_SEND: bool = True

    # Fast bcrypt rounds
    BCRYPT_LOG_ROUNDS: int = 4

    # Prometheus disabled in tests
    PROMETHEUS_METRICS_ENABLED: bool = False

    # Very short token lifetimes for security tests
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(seconds=60)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(minutes=5)

    # Celery executes tasks synchronously in tests
    CELERY_TASK_ALWAYS_EAGER: bool = True
    CELERY_TASK_EAGER_PROPAGATES: bool = True

    LOG_LEVEL: str = "WARNING"


class ProductionConfig(Config):
    """Production configuration.

    Validates that critical secrets are explicitly provided via env vars.
    Uses os.environ.get() so the module can be imported safely in all
    environments; secrets are validated at app startup by the factory.
    """

    DEBUG: bool = False
    TESTING: bool = False

    # Use .get() so the class can be defined without the env vars set.
    # The application factory will raise if these are still the defaults.
    SECRET_KEY: str = _env("SECRET_KEY", "CHANGE-ME-IN-PRODUCTION")
    JWT_SECRET_KEY: str = _env("JWT_SECRET_KEY", "CHANGE-JWT-KEY-IN-PRODUCTION")
    ENCRYPTION_KEY: str = _env("ENCRYPTION_KEY", "")

    # Tighter pool settings for production load
    SQLALCHEMY_ENGINE_OPTIONS: Dict[str, Any] = {
        **Config.SQLALCHEMY_ENGINE_OPTIONS,
        "pool_size": _env_int("DB_POOL_SIZE", 20),
        "max_overflow": _env_int("DB_MAX_OVERFLOW", 40),
        "pool_timeout": _env_int("DB_POOL_TIMEOUT", 30),
        "pool_recycle": _env_int("DB_POOL_RECYCLE", 3600),
        "pool_pre_ping": True,
        "echo": False,
    }

    # Stricter rate limits in production
    RATELIMIT_DEFAULT: str = _env("RATELIMIT_DEFAULT", "200 per day;50 per hour")
    RATELIMIT_LOGIN: str = _env("RATELIMIT_LOGIN", "5 per minute")

    LOG_LEVEL: str = _env("LOG_LEVEL", "WARNING")
    LOG_FORMAT: str = _env("LOG_FORMAT", "json")

    # Ensure sessions are fully secured
    SESSION_COOKIE_SECURE: bool = True
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"

    REMEMBER_COOKIE_SECURE: bool = True
    REMEMBER_COOKIE_HTTPONLY: bool = True


# ---------------------------------------------------------------------------
# Config registry
# ---------------------------------------------------------------------------

config_by_name: Dict[str, type] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    # Convenient aliases
    "dev": DevelopmentConfig,
    "test": TestingConfig,
    "prod": ProductionConfig,
    "default": DevelopmentConfig,
}

# Convenience: numeric log level from string
LOG_LEVEL_MAP: Dict[str, int] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}
