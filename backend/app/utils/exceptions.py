"""
Custom Exception Classes
========================
All application-specific exceptions inherit from AppError.
Each exception maps to an HTTP status code and error code string.

Usage:
    raise NotFoundError("User not found")
    raise ValidationError("Invalid input", details={"field": "error"})
"""


class AppError(Exception):
    """
    Base application exception class.

    All custom exceptions in the system should inherit from this class.
    Provides a consistent interface for error handling middleware.

    Attributes:
        message (str): Human-readable error description.
        status_code (int): HTTP status code to return.
        error_code (str): Machine-readable error identifier.
        details (dict|None): Optional additional error context.
    """

    status_code: int = 400
    error_code: str = "APP_ERROR"

    def __init__(
        self,
        message: str = "An application error occurred.",
        status_code: int = None,
        error_code: str = None,
        details: dict = None,
    ):
        """
        Initialize AppError.

        Args:
            message (str): Human-readable error message.
            status_code (int): Override default HTTP status code.
            error_code (str): Override default error code string.
            details (dict): Additional error context or field-level errors.
        """
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict:
        """
        Serialize exception to a dictionary suitable for JSON responses.

        Returns:
            dict: Error representation with code, message, and details.
        """
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
        }

    def __repr__(self) -> str:
        return (
            f"<{self.__class__.__name__} "
            f"status={self.status_code} "
            f"code={self.error_code} "
            f"message={self.message!r}>"
        )


# ---------------------------------------------------------------------------
# HTTP 404 – Resource Not Found
# ---------------------------------------------------------------------------


class NotFoundError(AppError):
    """
    Raised when a requested resource does not exist in the database.

    HTTP 404 Not Found.
    """

    status_code = 404
    error_code = "NOT_FOUND"

    def __init__(self, message: str = "The requested resource was not found.", details: dict = None):
        """
        Initialize NotFoundError.

        Args:
            message (str): Description of the missing resource.
            details (dict): Optional context (e.g. which ID was not found).
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# HTTP 403 – Forbidden
# ---------------------------------------------------------------------------


class PermissionDeniedError(AppError):
    """
    Raised when an authenticated user lacks the required permission.

    HTTP 403 Forbidden.
    """

    status_code = 403
    error_code = "PERMISSION_DENIED"

    def __init__(self, message: str = "You do not have permission to perform this action.", details: dict = None):
        """
        Initialize PermissionDeniedError.

        Args:
            message (str): Description of the denied action.
            details (dict): Optional context (e.g. required module/action).
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# HTTP 422 – Unprocessable Entity (Validation)
# ---------------------------------------------------------------------------


class ValidationError(AppError):
    """
    Raised when request data fails schema validation.

    HTTP 422 Unprocessable Entity.
    The *details* dict typically contains field-level validation errors.
    """

    status_code = 422
    error_code = "VALIDATION_ERROR"

    def __init__(self, message: str = "Input validation failed.", details: dict = None):
        """
        Initialize ValidationError.

        Args:
            message (str): General validation failure description.
            details (dict): Mapping of field names to their error messages.
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# HTTP 409 – Conflict
# ---------------------------------------------------------------------------


class ConflictError(AppError):
    """
    Raised when an operation would violate a uniqueness constraint
    or create a data conflict.

    HTTP 409 Conflict.
    """

    status_code = 409
    error_code = "CONFLICT"

    def __init__(self, message: str = "A conflict occurred with the current state of the resource.", details: dict = None):
        """
        Initialize ConflictError.

        Args:
            message (str): Description of the conflict.
            details (dict): Optional conflict context.
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# HTTP 401 – Unauthorized (Authentication Base)
# ---------------------------------------------------------------------------


class AuthenticationError(AppError):
    """
    Base class for all authentication-related errors.

    HTTP 401 Unauthorized.
    """

    status_code = 401
    error_code = "AUTHENTICATION_ERROR"

    def __init__(self, message: str = "Authentication failed.", details: dict = None):
        """
        Initialize AuthenticationError.

        Args:
            message (str): Authentication failure description.
            details (dict): Optional context.
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# HTTP 429 – Too Many Requests
# ---------------------------------------------------------------------------


class RateLimitError(AppError):
    """
    Raised when a client exceeds the allowed request rate.

    HTTP 429 Too Many Requests.
    """

    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"

    def __init__(self, message: str = "Too many requests. Please slow down and try again later.", details: dict = None):
        """
        Initialize RateLimitError.

        Args:
            message (str): Rate limit description.
            details (dict): Optional context (e.g. retry_after seconds).
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# HTTP 502 – Bad Gateway (External Service)
# ---------------------------------------------------------------------------


class ExternalServiceError(AppError):
    """
    Raised when an external service (email provider, SES, etc.) fails.

    HTTP 502 Bad Gateway.
    """

    status_code = 502
    error_code = "EXTERNAL_SERVICE_ERROR"

    def __init__(self, message: str = "An external service is temporarily unavailable.", details: dict = None):
        """
        Initialize ExternalServiceError.

        Args:
            message (str): Description of the service failure.
            details (dict): Optional context (e.g. service name, error detail).
        """
        super().__init__(message=message, details=details)


# ---------------------------------------------------------------------------
# Authentication Sub-exceptions (all 401)
# ---------------------------------------------------------------------------


class TokenExpiredError(AuthenticationError):
    """
    Raised when a JWT or any time-limited token has passed its expiry.

    HTTP 401 Unauthorized.
    """

    status_code = 401
    error_code = "TOKEN_EXPIRED"

    def __init__(self, message: str = "The token has expired. Please log in again.", details: dict = None):
        super().__init__(message=message, details=details)


class TokenInvalidError(AuthenticationError):
    """
    Raised when a JWT or any token fails signature or format validation.

    HTTP 401 Unauthorized.
    """

    status_code = 401
    error_code = "TOKEN_INVALID"

    def __init__(self, message: str = "The token is invalid or has been tampered with.", details: dict = None):
        super().__init__(message=message, details=details)


class MFARequiredError(AuthenticationError):
    """
    Raised when multi-factor authentication is required but not yet completed.

    HTTP 401 Unauthorized.
    The response body includes a *temp_token* for the MFA verification step.
    """

    status_code = 401
    error_code = "MFA_REQUIRED"

    def __init__(
        self,
        message: str = "Multi-factor authentication is required.",
        temp_token: str = None,
        details: dict = None,
    ):
        """
        Initialize MFARequiredError.

        Args:
            message (str): MFA requirement description.
            temp_token (str): Short-lived MFA temp token for the client.
            details (dict): Optional extra context.
        """
        details = details or {}
        if temp_token:
            details["temp_token"] = temp_token
        super().__init__(message=message, details=details)


class AccountLockedError(AuthenticationError):
    """
    Raised when a user account has been locked due to too many failed
    login attempts.

    HTTP 401 Unauthorized.
    """

    status_code = 401
    error_code = "ACCOUNT_LOCKED"

    def __init__(
        self,
        message: str = "Your account has been locked due to too many failed login attempts.",
        locked_until: str = None,
        details: dict = None,
    ):
        """
        Initialize AccountLockedError.

        Args:
            message (str): Lock description.
            locked_until (str): ISO datetime string when lock expires.
            details (dict): Optional extra context.
        """
        details = details or {}
        if locked_until:
            details["locked_until"] = locked_until
        super().__init__(message=message, details=details)


class AccountInactiveError(AuthenticationError):
    """
    Raised when a user account is marked as inactive or deleted.

    HTTP 401 Unauthorized.
    """

    status_code = 401
    error_code = "ACCOUNT_INACTIVE"

    def __init__(self, message: str = "Your account is inactive. Please contact your administrator.", details: dict = None):
        super().__init__(message=message, details=details)


class OrganizationInactiveError(AuthenticationError):
    """
    Raised when the organization associated with the user's account
    has been deactivated.

    HTTP 401 Unauthorized.
    """

    status_code = 401
    error_code = "ORG_INACTIVE"

    def __init__(self, message: str = "Your organization's account is inactive. Please contact support.", details: dict = None):
        super().__init__(message=message, details=details)
