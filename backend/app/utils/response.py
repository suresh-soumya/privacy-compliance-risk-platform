"""
API Response Utilities
======================
Standardized response envelope for all API endpoints.

All responses follow the envelope structure:
    {
        "success": bool,
        "data": any | null,
        "error": null | { "error_code": str, "message": str, "details": dict },
        "meta": {
            "timestamp": str,
            "api_version": str,
            "pagination": dict | null
        }
    }

Usage:
    from app.utils.response import success_response, error_response

    return success_response(data=user_dict, status_code=200)
    return error_response("NOT_FOUND", "User not found", status_code=404)
"""

from datetime import datetime, timezone
from typing import Any, Optional

from flask import jsonify

from app.utils.constants import API_VERSION

# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------


def _build_meta(pagination: Optional[dict] = None) -> dict:
    """
    Construct the *meta* block included in every API response.

    Args:
        pagination (dict|None): Optional pagination metadata with keys:
            total, page, per_page, pages, has_next, has_prev.

    Returns:
        dict: Meta block containing timestamp, api_version, and pagination.
    """
    return {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "api_version": API_VERSION,
        "pagination": pagination,
    }


# ---------------------------------------------------------------------------
# Public response builders
# ---------------------------------------------------------------------------


def success_response(
    data: Any = None,
    message: Optional[str] = None,
    status_code: int = 200,
    meta: Optional[dict] = None,
):
    """
    Build a successful API response.

    Args:
        data (any): The response payload. Can be a dict, list, or None.
        message (str|None): Optional human-readable success message.
            When provided it is added to the *data* envelope as
            ``{"message": message, ...data}`` if data is a dict, or
            wrapped in ``{"message": message, "result": data}`` otherwise.
        status_code (int): HTTP status code (default 200).
        meta (dict|None): Additional meta fields to merge with the standard meta.

    Returns:
        tuple: (flask.Response, int) suitable for returning from a route handler.
    """
    combined_meta = _build_meta()
    if meta:
        combined_meta.update(meta)

    # Handle message embedding
    if message and isinstance(data, dict):
        data = {"message": message, **data}
    elif message and data is None:
        data = {"message": message}
    elif message:
        data = {"message": message, "result": data}

    body = {
        "success": True,
        "data": data,
        "error": None,
        "meta": combined_meta,
    }
    return jsonify(body), status_code


def error_response(
    error_code: str,
    message: str,
    status_code: int = 400,
    details: Optional[dict] = None,
):
    """
    Build a standardized error API response.

    Args:
        error_code (str): Machine-readable error identifier (e.g. 'NOT_FOUND').
        message (str): Human-readable error description.
        status_code (int): HTTP status code (default 400).
        details (dict|None): Optional extra information (field errors, context).

    Returns:
        tuple: (flask.Response, int) suitable for returning from a route handler.
    """
    body = {
        "success": False,
        "data": None,
        "error": {
            "error_code": error_code,
            "message": message,
            "details": details or {},
        },
        "meta": _build_meta(),
    }
    return jsonify(body), status_code


def paginated_response(
    data: list,
    total: int,
    page: int,
    per_page: int,
    status_code: int = 200,
):
    """
    Build a paginated API response.

    Args:
        data (list): The list of items for the current page.
        total (int): Total number of items across all pages.
        page (int): Current page number (1-indexed).
        per_page (int): Number of items per page.
        status_code (int): HTTP status code (default 200).

    Returns:
        tuple: (flask.Response, int) suitable for returning from a route handler.

    Example response meta::

        "pagination": {
            "total": 150,
            "page": 2,
            "per_page": 20,
            "pages": 8,
            "has_next": true,
            "has_prev": true
        }
    """
    import math

    pages = math.ceil(total / per_page) if per_page > 0 else 0
    pagination = {
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "has_next": page < pages,
        "has_prev": page > 1,
    }
    body = {
        "success": True,
        "data": data,
        "error": None,
        "meta": _build_meta(pagination=pagination),
    }
    return jsonify(body), status_code


def created_response(data: Any = None, message: str = "Created successfully"):
    """
    Build a 201 Created API response.

    Args:
        data (any): The newly created resource representation.
        message (str): Success message (default 'Created successfully').

    Returns:
        tuple: (flask.Response, 201)
    """
    return success_response(data=data, message=message, status_code=201)


def no_content_response():
    """
    Build a 204 No Content response (no body).

    Used for successful DELETE operations and similar no-body responses.

    Returns:
        tuple: ('', 204)
    """
    return "", 204
