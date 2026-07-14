"""
Auth Sub-Package
================
Exports the ``auth_bp`` Flask Blueprint so the application factory
can register it with a single import.

Usage inside ``app/__init__.py``::

    from app.api.auth import auth_bp
    app.register_blueprint(auth_bp)
"""

from app.api.auth.routes import auth_bp  # noqa: F401

__all__ = ["auth_bp"]
