"""
Security Utilities
==================
Password hashing, token generation, TOTP/MFA helpers, and security sanitisers.

Dependencies:
    bcrypt          — password hashing (work factor 12)
    secrets         — CSPRNG token generation
    bleach          — HTML sanitisation
    pyotp           — TOTP / RFC-6238 implementation
    hashlib         — SHA-256 checksum computation

All public functions are stateless pure helpers with no I/O side effects.
"""

import hashlib
import json
import re
import secrets
import string
import uuid
from typing import Dict, List

import bcrypt
import bleach
import pyotp

# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

_BCRYPT_ROUNDS = 12
_ALLOWED_TAGS: List[str] = []  # strip ALL HTML tags


def hash_password(password: str) -> str:
    """
    Hash a plain-text password using bcrypt with work factor 12.

    Args:
        password (str): Plain-text password to hash.

    Returns:
        str: bcrypt hash string (60 chars, includes salt and cost).

    Raises:
        ValueError: If password is empty or not a string.
    """
    if not password or not isinstance(password, str):
        raise ValueError("Password must be a non-empty string.")
    encoded = password.encode("utf-8")
    hashed = bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=_BCRYPT_ROUNDS))
    return hashed.decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """
    Verify a plain-text password against its bcrypt hash.

    Uses a constant-time comparison to prevent timing attacks.

    Args:
        password (str): Plain-text password supplied by the user.
        hashed (str): bcrypt hash stored in the database.

    Returns:
        bool: True if the password matches, False otherwise.
    """
    if not password or not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def validate_password_strength(password: str) -> Dict:
    """
    Check a password against the platform's strength policy.

    Rules enforced:
        - Minimum 12 characters
        - At least 1 uppercase letter (A-Z)
        - At least 1 lowercase letter (a-z)
        - At least 1 digit (0-9)
        - At least 1 special character from: !@#$%^&*()_+-=[]{}|;:',.<>?/`~

    Args:
        password (str): Password to validate.

    Returns:
        dict: ``{"valid": bool, "errors": [str, ...]}``
            *errors* is an empty list when *valid* is True.
    """
    errors: List[str] = []

    if not password or len(password) < 12:
        errors.append("Password must be at least 12 characters long.")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        errors.append("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        errors.append("Password must contain at least one digit.")
    if not re.search(r"[!@#$%^&*()\-_=+\[\]{}|;:',.<>?/`~]", password):
        errors.append("Password must contain at least one special character.")

    return {"valid": len(errors) == 0, "errors": errors}


# ---------------------------------------------------------------------------
# Token / ID generation
# ---------------------------------------------------------------------------


def generate_secure_token(length: int = 64) -> str:
    """
    Generate a cryptographically secure random hex token.

    Uses Python's ``secrets`` module backed by the OS CSPRNG.

    Args:
        length (int): Number of hex characters in the output.
            Each byte produces 2 hex chars, so ``length=64`` yields
            a 256-bit token. Must be even and >= 16.

    Returns:
        str: Lowercase hex string of the requested length.

    Raises:
        ValueError: If length is less than 16 or not even.
    """
    if length < 16 or length % 2 != 0:
        raise ValueError("Token length must be an even number >= 16.")
    return secrets.token_hex(length // 2)


def generate_session_id() -> str:
    """
    Generate a UUID4-based session identifier.

    The session ID is used as a unique reference for user sessions
    stored in Redis and the UserSession table.

    Returns:
        str: Hyphenated UUID4 string (e.g. '550e8400-e29b-41d4-a716-446655440000').
    """
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Input sanitisation
# ---------------------------------------------------------------------------


def sanitize_input(value: str) -> str:
    """
    Strip all HTML tags from a string to prevent stored XSS.

    Uses the *bleach* library which is safe even against malformed HTML.

    Args:
        value (str): User-supplied string that may contain HTML.

    Returns:
        str: Cleaned string with all HTML tags removed.
    """
    if not isinstance(value, str):
        return value
    return bleach.clean(value, tags=_ALLOWED_TAGS, strip=True).strip()


# ---------------------------------------------------------------------------
# Checksum
# ---------------------------------------------------------------------------


def compute_checksum(data: dict) -> str:
    """
    Compute a SHA-256 checksum over a dictionary's canonical JSON representation.

    The dictionary is serialised with sorted keys and no extra whitespace to
    ensure the checksum is deterministic regardless of insertion order.

    Args:
        data (dict): Arbitrary dictionary to checksum.

    Returns:
        str: 64-character lowercase hex SHA-256 digest.
    """
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Email / phone masking (PII helpers)
# ---------------------------------------------------------------------------


def mask_email(email: str) -> str:
    """
    Mask an email address for safe display / logging (PII protection).

    The local part is truncated to 2 chars followed by ``**``.

    Example:
        ``john.doe@example.com`` → ``jo**@example.com``

    Args:
        email (str): Full email address.

    Returns:
        str: Masked email address.  Returns the original value unchanged
            if it cannot be parsed as an email.
    """
    if not email or "@" not in email:
        return email
    local, _, domain = email.partition("@")
    visible = local[:2] if len(local) >= 2 else local[:1]
    return f"{visible}**@{domain}"


def mask_phone(phone: str) -> str:
    """
    Mask a phone number showing only the last 4 digits.

    Example:
        ``+91-9876543210`` → ``***-***-3210``

    Args:
        phone (str): Phone number string (any format).

    Returns:
        str: Masked phone number showing only last 4 digits.
    """
    if not phone:
        return phone
    digits = re.sub(r"\D", "", phone)
    last4 = digits[-4:] if len(digits) >= 4 else digits
    return f"***-***-{last4}"


# ---------------------------------------------------------------------------
# TOTP / MFA helpers
# ---------------------------------------------------------------------------


def generate_totp_secret() -> str:
    """
    Generate a random 32-character base32 TOTP secret.

    The secret is compatible with Google Authenticator, Authy, and
    any RFC-6238-compliant TOTP app.

    Returns:
        str: 32-character uppercase base32 string.
    """
    return pyotp.random_base32(length=32)


def get_totp_uri(secret: str, email: str, issuer: str = "PCRAP") -> str:
    """
    Build an ``otpauth://`` URI suitable for encoding into a QR code.

    Args:
        secret (str): The base32 TOTP secret for this user.
        email (str): The user's email address (used as the account name).
        issuer (str): Application name shown in the authenticator app
            (default: ``'PCRAP'``).

    Returns:
        str: ``otpauth://totp/`` URI string.
    """
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=email, issuer_name=issuer)


def verify_totp(secret: str, code: str) -> bool:
    """
    Verify a 6-digit TOTP code against a base32 secret.

    Accepts a clock drift of ±1 interval (30 seconds) to handle
    minor clock skew between client and server.

    Args:
        secret (str): The user's base32 TOTP secret (decrypted).
        code (str): The 6-digit code submitted by the user.

    Returns:
        bool: True if the code is valid within the allowed window.
    """
    if not secret or not code:
        return False
    try:
        totp = pyotp.TOTP(secret)
        return totp.verify(code, valid_window=1)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Backup codes
# ---------------------------------------------------------------------------

_BACKUP_CODE_CHARS = string.ascii_uppercase + string.digits
_BACKUP_CODE_LENGTH = 8


def generate_backup_codes(count: int = 8) -> List[str]:
    """
    Generate a list of one-time MFA backup codes.

    Each code is 8 characters drawn from [A-Z0-9], formatted as
    two groups of 4 separated by a hyphen (e.g. ``ABCD-1234``).

    Args:
        count (int): Number of backup codes to generate (default 8).

    Returns:
        list[str]: List of plain-text backup codes.
    """
    codes = []
    for _ in range(count):
        raw = "".join(secrets.choice(_BACKUP_CODE_CHARS) for _ in range(_BACKUP_CODE_LENGTH))
        codes.append(f"{raw[:4]}-{raw[4:]}")
    return codes


def hash_backup_code(code: str) -> str:
    """
    Hash a backup code using SHA-256 for storage.

    The raw code is normalised (stripped, upper-cased, hyphen removed)
    before hashing so lookups are format-insensitive.

    Args:
        code (str): Plain-text backup code (e.g. ``'ABCD-1234'``).

    Returns:
        str: 64-character hex SHA-256 digest.
    """
    normalised = code.strip().upper().replace("-", "")
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()


def verify_backup_code(code: str, hashed: str) -> bool:
    """
    Verify a plain-text backup code against its stored hash.

    Uses a constant-time comparison to prevent timing side-channels.

    Args:
        code (str): Plain-text backup code supplied by the user.
        hashed (str): Stored SHA-256 hash of the original backup code.

    Returns:
        bool: True if the code matches the hash.
    """
    if not code or not hashed:
        return False
    return secrets.compare_digest(hash_backup_code(code), hashed)
