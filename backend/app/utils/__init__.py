"""
Utils Package
=============
Convenience re-exports from the ``app.utils`` sub-package.

Allows callers to write::

    from app.utils import hash_password, success_response, AppError
"""

from app.utils.constants import (
    API_PREFIX,
    API_VERSION,
    ACTION_NAMES,
    MODULE_NAMES,
    RISK_LEVEL_COLORS,
    RISK_SCORE_THRESHOLDS,
)
from app.utils.exceptions import (
    AppError,
    AccountInactiveError,
    AccountLockedError,
    AuthenticationError,
    ConflictError,
    ExternalServiceError,
    MFARequiredError,
    NotFoundError,
    OrganizationInactiveError,
    PermissionDeniedError,
    RateLimitError,
    TokenExpiredError,
    TokenInvalidError,
    ValidationError,
)
from app.utils.response import (
    created_response,
    error_response,
    no_content_response,
    paginated_response,
    success_response,
)
from app.utils.security import (
    compute_checksum,
    generate_backup_codes,
    generate_secure_token,
    generate_session_id,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    mask_email,
    sanitize_input,
    validate_password_strength,
    verify_backup_code,
    verify_password,
    verify_totp,
)

__all__ = [
    # constants
    "API_PREFIX",
    "API_VERSION",
    "ACTION_NAMES",
    "MODULE_NAMES",
    "RISK_LEVEL_COLORS",
    "RISK_SCORE_THRESHOLDS",
    # exceptions
    "AppError",
    "AccountInactiveError",
    "AccountLockedError",
    "AuthenticationError",
    "ConflictError",
    "ExternalServiceError",
    "MFARequiredError",
    "NotFoundError",
    "OrganizationInactiveError",
    "PermissionDeniedError",
    "RateLimitError",
    "TokenExpiredError",
    "TokenInvalidError",
    "ValidationError",
    # response helpers
    "created_response",
    "error_response",
    "no_content_response",
    "paginated_response",
    "success_response",
    # security
    "compute_checksum",
    "generate_backup_codes",
    "generate_secure_token",
    "generate_session_id",
    "generate_totp_secret",
    "get_totp_uri",
    "hash_password",
    "mask_email",
    "sanitize_input",
    "validate_password_strength",
    "verify_backup_code",
    "verify_password",
    "verify_totp",
]
