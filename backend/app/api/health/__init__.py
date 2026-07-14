"""
Health Sub-Package
==================
Exports the ``health_bp`` Flask Blueprint.
"""

from app.api.health.routes import health_bp  # noqa: F401

__all__ = ["health_bp"]
