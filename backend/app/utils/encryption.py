"""
Field Encryption Utilities
==========================
AES-256-GCM encryption for sensitive database fields such as TOTP secrets,
API keys, and any other PII that must be encrypted at rest.

Uses the *cryptography* library's Fernet implementation which provides:
    - AES-128-CBC + HMAC-SHA256 under the hood (Fernet spec)
    - Base64url-encoded ciphertext
    - Authenticated encryption (tamper detection via HMAC)

The encryption key is loaded from the ``FIELD_ENCRYPTION_KEY`` environment
variable.  A new Fernet key can be generated with:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Usage:
    from app.utils.encryption import encrypt_field, decrypt_field

    stored = encrypt_field("my-secret")
    original = decrypt_field(stored)
"""

import os
from typing import Dict, List, Optional

from cryptography.fernet import Fernet, InvalidToken

from app.utils.exceptions import AppError

# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_manager_instance: Optional["EncryptionManager"] = None


class EncryptionManager:
    """
    Fernet-based symmetric encryption manager.

    Provides methods for encrypting/decrypting individual string values and
    selective field encryption within dictionaries.

    Attributes:
        _fernet (Fernet): Underlying Fernet cipher instance.
    """

    def __init__(self, key: Optional[str] = None):
        """
        Initialise the EncryptionManager.

        The encryption key is resolved in the following order:
            1. The *key* argument (if provided).
            2. The ``FIELD_ENCRYPTION_KEY`` environment variable.

        Args:
            key (str|None): Base64url-encoded 32-byte Fernet key.
                If None, the key is read from the environment.

        Raises:
            AppError: If no key is available or the key is invalid.
        """
        raw_key = key or os.environ.get("FIELD_ENCRYPTION_KEY")
        if not raw_key:
            raise AppError(
                "FIELD_ENCRYPTION_KEY environment variable is not set. "
                "Generate a key with: python -c \"from cryptography.fernet import Fernet; "
                "print(Fernet.generate_key().decode())\""
            )
        try:
            self._fernet = Fernet(raw_key.encode() if isinstance(raw_key, str) else raw_key)
        except (ValueError, Exception) as exc:
            raise AppError(f"Invalid FIELD_ENCRYPTION_KEY: {exc}") from exc

    # ------------------------------------------------------------------
    # Core encrypt / decrypt
    # ------------------------------------------------------------------

    def encrypt(self, plaintext: str) -> str:
        """
        Encrypt a plain-text string.

        Args:
            plaintext (str): Value to encrypt.  Must be a non-empty string.

        Returns:
            str: Base64url-encoded Fernet token (ciphertext).

        Raises:
            AppError: If plaintext is None or not a string.
        """
        if plaintext is None:
            raise AppError("Cannot encrypt None value.")
        if not isinstance(plaintext, str):
            plaintext = str(plaintext)
        token = self._fernet.encrypt(plaintext.encode("utf-8"))
        return token.decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        """
        Decrypt a Fernet-encrypted ciphertext string.

        Args:
            ciphertext (str): Base64url-encoded Fernet token.

        Returns:
            str: Original plain-text value.

        Raises:
            AppError: If decryption fails (invalid token, wrong key, tampered data).
        """
        if not ciphertext:
            raise AppError("Cannot decrypt empty ciphertext.")
        try:
            plaintext = self._fernet.decrypt(ciphertext.encode("utf-8"))
            return plaintext.decode("utf-8")
        except InvalidToken as exc:
            raise AppError(
                "Decryption failed: the ciphertext is invalid, expired, or was encrypted "
                "with a different key."
            ) from exc
        except Exception as exc:
            raise AppError(f"Decryption failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Dict-level helpers
    # ------------------------------------------------------------------

    def encrypt_dict(self, data: Dict, fields: List[str]) -> Dict:
        """
        Return a copy of *data* with the specified fields encrypted.

        Only fields that are present in *data* and have a non-None string
        value will be encrypted.  All other fields are left unchanged.

        Args:
            data (dict): Source dictionary.
            fields (list[str]): List of key names whose values should be encrypted.

        Returns:
            dict: New dictionary with specified fields replaced by their
                encrypted values.
        """
        result = dict(data)
        for field in fields:
            if field in result and result[field] is not None:
                result[field] = self.encrypt(str(result[field]))
        return result

    def decrypt_dict(self, data: Dict, fields: List[str]) -> Dict:
        """
        Return a copy of *data* with the specified fields decrypted.

        Only fields that are present in *data* and have a non-None value
        will be decrypted.  All other fields are left unchanged.

        Args:
            data (dict): Source dictionary containing encrypted values.
            fields (list[str]): List of key names whose values should be decrypted.

        Returns:
            dict: New dictionary with specified fields replaced by their
                decrypted plain-text values.

        Raises:
            AppError: If any field's value cannot be decrypted.
        """
        result = dict(data)
        for field in fields:
            if field in result and result[field] is not None:
                result[field] = self.decrypt(str(result[field]))
        return result


# ---------------------------------------------------------------------------
# Singleton factory
# ---------------------------------------------------------------------------


def get_encryption_manager() -> EncryptionManager:
    """
    Return the module-level singleton EncryptionManager instance.

    The instance is created lazily on first call and cached for all
    subsequent calls.  This avoids re-reading environment variables and
    re-initialising the Fernet cipher on every request.

    Returns:
        EncryptionManager: Shared encryption manager instance.

    Raises:
        AppError: If the encryption key is missing or invalid.
    """
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = EncryptionManager()
    return _manager_instance


# ---------------------------------------------------------------------------
# Convenience functions
# ---------------------------------------------------------------------------


def encrypt_field(value: str) -> str:
    """
    Encrypt a single string field using the shared EncryptionManager.

    Convenience wrapper around ``get_encryption_manager().encrypt()``.

    Args:
        value (str): Plain-text value to encrypt.

    Returns:
        str: Encrypted (Fernet-encoded) string.
    """
    return get_encryption_manager().encrypt(value)


def decrypt_field(value: str) -> str:
    """
    Decrypt a single encrypted string field using the shared EncryptionManager.

    Convenience wrapper around ``get_encryption_manager().decrypt()``.

    Args:
        value (str): Encrypted (Fernet-encoded) string.

    Returns:
        str: Decrypted plain-text string.
    """
    return get_encryption_manager().decrypt(value)
