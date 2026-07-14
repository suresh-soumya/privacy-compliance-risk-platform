"""
Authentication Blueprint
========================
Handles all ``/api/v1/auth/*`` routes for the PCRAP platform.

Routes
------
POST /api/v1/auth/register  — Create a new user account
POST /api/v1/auth/login     — Obtain JWT access + refresh tokens
POST /api/v1/auth/refresh   — Exchange refresh token for new access token
POST /api/v1/auth/logout    — Revoke the current access token
GET  /api/v1/auth/me        — Return the authenticated user's profile

Design principles
-----------------
* Controllers are thin: validate → call service → return response.
* All business logic lives in ``app.services.auth_service``.
* Rate limiting is applied at the decorator level via ``app.extensions.limiter``.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Dict

from flask import Blueprint, g, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)

from app.extensions import db, get_redis_client, limiter
from app.models.organization import Organization
from app.models.role import Role
from app.models.user import User
from app.utils.constants import (
    ACCESS_TOKEN_TTL_SECONDS,
    MAX_FAILED_ATTEMPTS,
    LOCKOUT_MINUTES,
    REDIS_PREFIX_BLOCKLIST,
    REDIS_PREFIX_REFRESH,
)
from app.utils.exceptions import (
    AccountInactiveError,
    AccountLockedError,
    AppError,
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.utils.response import (
    created_response,
    error_response,
    success_response,
)
from app.utils.security import (
    generate_session_id,
    hash_password,
    validate_password_strength,
    verify_password,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Blueprint
# ---------------------------------------------------------------------------

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


# ---------------------------------------------------------------------------
# Helper: build public user dict
# ---------------------------------------------------------------------------


def _user_to_dict(user: User) -> Dict[str, Any]:
    """Return a JSON-safe representation of the authenticated user."""
    role_name = user.role.role_name if user.role else None
    permissions: list = []
    if user.role and hasattr(user.role, "permissions"):
        permissions = [
            f"{p.module}.{p.action}" for p in user.role.permissions
        ]
    return {
        "id": user.id,
        "org_id": user.org_id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": f"{user.first_name} {user.last_name}".strip(),
        "role": role_name,
        "permissions": permissions,
        "is_mfa_enabled": user.is_mfa_enabled,
        "last_login_at": (
            user.last_login_at.isoformat() if user.last_login_at else None
        ),
    }


# ---------------------------------------------------------------------------
# Helper: issue token pair and store refresh in Redis
# ---------------------------------------------------------------------------


def _issue_tokens(user: User, remember_me: bool = False) -> Dict[str, Any]:
    """
    Create JWT access + refresh token pair for *user*.

    The refresh token is stored in Redis so it can be rotated or revoked.
    A unique ``session_id`` is embedded in both tokens to tie them together.

    Parameters
    ----------
    user        : Authenticated User model instance.
    remember_me : If True, refresh TTL is 30 days; otherwise 7 days.

    Returns
    -------
    dict with keys: access_token, refresh_token, token_type, expires_in,
    session_id.
    """
    session_id = generate_session_id()
    permissions = []
    if user.role and hasattr(user.role, "permissions"):
        permissions = [f"{p.module}.{p.action}" for p in user.role.permissions]

    additional_claims = {
        "org_id": user.org_id,
        "role": user.role.role_name if user.role else None,
        "permissions": permissions,
        "session_id": session_id,
        "token_type": "access",
    }

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims=additional_claims,
    )

    refresh_claims = {
        "session_id": session_id,
        "token_type": "refresh",
    }
    refresh_ttl_days = 30 if remember_me else 7
    refresh_token = create_refresh_token(
        identity=str(user.id),
        additional_claims=refresh_claims,
        expires_delta=timedelta(days=refresh_ttl_days),
    )

    # Store refresh token in Redis for rotation / revocation
    try:
        r = get_redis_client()
        redis_key = f"{REDIS_PREFIX_REFRESH}{session_id}"
        r.setex(redis_key, refresh_ttl_days * 86400, refresh_token)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable — refresh token not persisted: %s", exc)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_TTL_SECONDS,
        "session_id": session_id,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@auth_bp.route("/register", methods=["POST"])
@limiter.limit("10 per hour")
def register():
    """
    Register a new user account.

    Request body (JSON)
    -------------------
    org_name    : str  — Organisation display name (creates a new org)
    first_name  : str
    last_name   : str
    email       : str  — Must be unique across the platform
    password    : str  — Min 12 chars; must pass strength check

    Responses
    ---------
    201 — User and organisation created; JWT token pair returned.
    409 — Email already registered.
    422 — Validation failed.
    """
    data = request.get_json(silent=True) or {}

    # --- Validate required fields ---
    required = ["org_name", "first_name", "last_name", "email", "password"]
    missing = [f for f in required if not data.get(f, "").strip()]
    if missing:
        return error_response(
            "VALIDATION_ERROR",
            "Missing required fields.",
            422,
            details={"missing": missing},
        )

    email = data["email"].strip().lower()
    password = data["password"]
    first_name = data["first_name"].strip()
    last_name = data["last_name"].strip()
    org_name = data["org_name"].strip()

    # --- Password strength ---
    strength = validate_password_strength(password)
    if not strength["valid"]:
        return error_response(
            "VALIDATION_ERROR",
            "Password does not meet strength requirements.",
            422,
            details={"password": strength["errors"]},
        )

    # --- Duplicate email check ---
    if User.query.filter_by(email=email).first():
        return error_response(
            "CONFLICT",
            "An account with this email address already exists.",
            409,
        )

    try:
        # 1. Create organisation
        org = Organization(
            org_name=org_name,
            legal_name=org_name,
            country=data.get("country", "IN"),
            timezone=data.get("timezone", "Asia/Kolkata"),
            is_active=True,
        )
        db.session.add(org)
        db.session.flush()  # get org.id without committing

        # 2. Resolve or create default role (data_owner for self-registered users)
        role = Role.query.filter_by(role_name="data_owner").first()
        if not role:
            # Fall back to first available role
            role = Role.query.first()

        # 3. Create user
        user = User(
            org_id=org.id,
            role_id=role.id if role else None,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=hash_password(password),
            is_active=True,
            email_verified=False,
        )
        db.session.add(user)
        db.session.commit()

        logger.info("New user registered: %s (org_id=%s)", email, org.id)

        # 4. Issue tokens
        tokens = _issue_tokens(user)

        return created_response(
            data={
                "user": _user_to_dict(user),
                "tokens": tokens,
            },
            message="Account created successfully.",
        )

    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        logger.exception("Registration failed for %s: %s", email, exc)
        return error_response(
            "REGISTRATION_ERROR",
            "Account registration failed. Please try again.",
            500,
        )


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("5 per 15 minutes")
def login():
    """
    Authenticate a user and return a JWT token pair.

    Request body (JSON)
    -------------------
    email       : str
    password    : str
    remember_me : bool  (optional, default false — extends refresh TTL to 30d)

    Responses
    ---------
    200 — Authenticated; tokens returned.
    401 — Invalid credentials / account locked / inactive.
    422 — Missing fields.
    """
    data = request.get_json(silent=True) or {}

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    remember_me = bool(data.get("remember_me", False))

    if not email or not password:
        return error_response(
            "VALIDATION_ERROR",
            "Email and password are required.",
            422,
        )

    # Lookup user
    user: User = User.query.filter_by(email=email).first()

    if not user:
        # Generic message — do not reveal whether email exists
        return error_response("INVALID_CREDENTIALS", "Invalid email or password.", 401)

    # Check account locked
    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        unlock_at = user.locked_until.strftime("%H:%M UTC")
        return error_response(
            "ACCOUNT_LOCKED",
            f"Account is locked due to too many failed attempts. "
            f"Try again after {unlock_at}.",
            401,
        )

    # Check account active
    if not user.is_active:
        return error_response(
            "ACCOUNT_INACTIVE",
            "Your account has been deactivated. Contact your administrator.",
            401,
        )

    # Check organisation active
    org = Organization.query.get(user.org_id)
    if org and not org.is_active:
        return error_response(
            "ORG_INACTIVE",
            "Your organisation account is inactive. Contact support.",
            401,
        )

    # Verify password
    if not verify_password(password, user.password_hash):
        # Increment failed attempts
        user.failed_attempts = (user.failed_attempts or 0) + 1
        if user.failed_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = datetime.now(timezone.utc) + timedelta(
                minutes=LOCKOUT_MINUTES
            )
            logger.warning(
                "Account locked after %d failed attempts: %s",
                user.failed_attempts,
                email,
            )
        db.session.commit()
        return error_response("INVALID_CREDENTIALS", "Invalid email or password.", 401)

    # Reset failed attempts on success
    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()

    tokens = _issue_tokens(user, remember_me=remember_me)

    logger.info("User logged in: %s", email)
    return success_response(
        data={
            "user": _user_to_dict(user),
            "tokens": tokens,
        },
        message="Login successful.",
    )


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """
    Issue a new access token using a valid refresh token.

    Implements refresh token rotation: the old refresh token is revoked
    and a new one is issued.

    Authorization header
    --------------------
    Bearer <refresh_token>

    Responses
    ---------
    200 — New access_token (and rotated refresh_token) returned.
    401 — Refresh token invalid / expired / revoked.
    """
    user_id = get_jwt_identity()
    claims = get_jwt()
    old_session_id = claims.get("session_id", "")

    user: User = User.query.get(int(user_id))
    if not user or not user.is_active:
        return error_response("UNAUTHORIZED", "User not found or inactive.", 401)

    # Revoke old refresh token in Redis
    try:
        r = get_redis_client()
        old_key = f"{REDIS_PREFIX_REFRESH}{old_session_id}"
        r.delete(old_key)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis error during refresh rotation: %s", exc)

    tokens = _issue_tokens(user)

    return success_response(
        data={"tokens": tokens},
        message="Token refreshed successfully.",
    )


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    """
    Revoke the current access token (add JTI to blocklist).

    Also removes the associated refresh token from Redis.

    Authorization header
    --------------------
    Bearer <access_token>

    Responses
    ---------
    200 — Logged out.
    401 — No valid token provided.
    """
    claims = get_jwt()
    jti: str = claims.get("jti", "")
    session_id: str = claims.get("session_id", "")

    try:
        r = get_redis_client()
        # Add JTI to blocklist (TTL = remaining access token lifetime + buffer)
        blocklist_key = f"{REDIS_PREFIX_BLOCKLIST}{jti}"
        r.setex(blocklist_key, ACCESS_TOKEN_TTL_SECONDS + 60, "1")

        # Remove refresh token
        if session_id:
            refresh_key = f"{REDIS_PREFIX_REFRESH}{session_id}"
            r.delete(refresh_key)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis error during logout: %s", exc)

    logger.info("User logged out: identity=%s", get_jwt_identity())
    return success_response(message="Logged out successfully.")


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    """
    Return the currently authenticated user's profile.

    Authorization header
    --------------------
    Bearer <access_token>

    Responses
    ---------
    200 — User profile returned.
    401 — Not authenticated.
    404 — User record not found.
    """
    user_id = get_jwt_identity()
    user: User = User.query.get(int(user_id))
    if not user:
        return error_response("NOT_FOUND", "User account not found.", 404)

    return success_response(data={"user": _user_to_dict(user)})
