"""
Application Constants
=====================
Magic strings, numeric thresholds, and shared enumerations used
throughout the Privacy Compliance & Risk Assessment Platform.

Import pattern::

    from app.utils.constants import API_VERSION, RISK_LEVEL_COLORS
"""

from __future__ import annotations

import enum

# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

API_VERSION: str = "v1"
API_PREFIX: str = f"/api/{API_VERSION}"

# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

DEFAULT_PAGE_SIZE: int = 20
MAX_PAGE_SIZE: int = 100

# ---------------------------------------------------------------------------
# File uploads
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_MB: int = 25
MAX_FILE_SIZE_BYTES: int = MAX_FILE_SIZE_MB * 1024 * 1024

ALLOWED_FILE_TYPES: dict = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "csv": "text/csv",
}

# ---------------------------------------------------------------------------
# JWT token types  (stored in custom claim ``token_type``)
# ---------------------------------------------------------------------------


class JWTTokenType(str, enum.Enum):
    """JWT token type identifiers placed in the ``token_type`` claim."""

    ACCESS = "access"
    REFRESH = "refresh"
    MFA_TEMP = "mfa_temp"
    RESET = "reset"


# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------

RISK_SCORE_THRESHOLDS: dict = {
    "low": (1, 4),
    "medium": (5, 9),
    "high": (10, 16),
    "critical": (17, 25),
}

RISK_LEVEL_COLORS: dict = {
    "low": "#27AE60",
    "medium": "#F39C12",
    "high": "#E67E22",
    "critical": "#E74C3C",
    "unknown": "#95A5A6",
}

# ---------------------------------------------------------------------------
# Compliance scoring
# ---------------------------------------------------------------------------

COMPLIANCE_SCORE_LABELS: dict = {
    "excellent": 90,   # score >= 90
    "good": 80,        # score >= 80
    "moderate": 70,    # score >= 70
    "poor": 0,         # score < 70
}

# ---------------------------------------------------------------------------
# Severity colours (incidents, alerts)
# ---------------------------------------------------------------------------

SEVERITY_COLORS: dict = {
    "low": "#27AE60",
    "medium": "#F39C12",
    "high": "#E67E22",
    "critical": "#E74C3C",
}

# ---------------------------------------------------------------------------
# Audit / RBAC — module and action name constants
# ---------------------------------------------------------------------------


class ModuleName(str, enum.Enum):
    """Module identifiers used in audit logs and RBAC permission checks."""

    AUTH = "auth"
    DASHBOARD = "dashboard"
    ASSESSMENT = "assessment"
    QUESTIONNAIRE = "questionnaire"
    RISK = "risk"
    COMPLIANCE = "compliance"
    INCIDENT = "incident"
    DSAR = "dsar"
    ROPA = "ropa"
    REPORT = "report"
    RECOMMENDATION = "recommendation"
    ADMIN = "admin"
    USER = "user"
    ORGANIZATION = "organization"


class ActionName(str, enum.Enum):
    """Action identifiers used in audit logs and RBAC permission checks."""

    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    APPROVE = "approve"
    REJECT = "reject"
    EXPORT = "export"
    IMPORT = "import"
    LOGIN = "login"
    LOGOUT = "logout"
    ENABLE = "enable"
    DISABLE = "disable"
    ASSIGN = "assign"
    SUBMIT = "submit"
    VERIFY = "verify"


# Backward-compatible plain dicts for places that don't import the enum
MODULE_NAMES: dict = {m.name: m.value for m in ModuleName}
ACTION_NAMES: dict = {a.name: a.value for a in ActionName}

# ---------------------------------------------------------------------------
# Security thresholds
# ---------------------------------------------------------------------------

MAX_FAILED_ATTEMPTS: int = 5      # login failures before lockout
LOCKOUT_MINUTES: int = 15         # account lock duration in minutes
MAX_ACTIVE_SESSIONS: int = 3      # max concurrent sessions per user
PASSWORD_HISTORY_LIMIT: int = 5   # last N passwords that cannot be reused

# ---------------------------------------------------------------------------
# Compliance / regulatory
# ---------------------------------------------------------------------------

DEFAULT_SLA_DAYS: int = 30        # DSAR response window (days)
BREACH_NOTIFY_HOURS: int = 72     # GDPR Art.33 notification deadline
MFA_TOTP_WINDOW: int = 1          # TOTP windows to accept (±N × 30 s)

# ---------------------------------------------------------------------------
# Redis key prefixes
# ---------------------------------------------------------------------------

REDIS_PREFIX_BLOCKLIST: str = "pcarp:blocklist:"
REDIS_PREFIX_REFRESH: str = "pcarp:refresh:"
REDIS_PREFIX_MFA_TEMP: str = "pcarp:mfa_temp:"
REDIS_PREFIX_PWD_RESET: str = "pcarp:pwd_reset:"
REDIS_PREFIX_SESSION: str = "pcarp:session:"
REDIS_PREFIX_RATE: str = "pcarp:rate:"

# ---------------------------------------------------------------------------
# Token TTLs (seconds) — mirrored from Config for non-app-context usage
# ---------------------------------------------------------------------------

ACCESS_TOKEN_TTL_SECONDS: int = 900          # 15 minutes
REFRESH_TOKEN_TTL_SECONDS: int = 604_800     # 7 days
REFRESH_TOKEN_REMEMBER_TTL: int = 2_592_000  # 30 days
MFA_TEMP_TOKEN_TTL_SECONDS: int = 300        # 5 minutes
PWD_RESET_TOKEN_TTL_SECONDS: int = 3_600     # 1 hour
