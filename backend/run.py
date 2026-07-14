"""
run.py — Development Entry Point
=================================
Starts the Flask development server with hot-reloading enabled.

Usage::

    python run.py

Production (Gunicorn)::

    gunicorn "app:create_app('production')" \\
        --workers 4 \\
        --worker-class gevent \\
        --worker-connections 1000 \\
        --bind 0.0.0.0:8000 \\
        --timeout 120 \\
        --keepalive 5 \\
        --access-logfile -

Notes
-----
* ``python run.py`` is for **development only**.
* In Docker / production the ``wsgi.py`` module is used instead.
* ``FLASK_ENV`` / ``FLASK_DEBUG`` can be overridden via the shell or .env.
"""

from __future__ import annotations

import os

# Ensure python-dotenv loads .env before anything else reads os.environ
from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

# Resolve environment (development by default for run.py)
_config_name = os.environ.get("FLASK_ENV", "development")

app = create_app(_config_name)

if __name__ == "__main__":
    host = os.environ.get("FLASK_RUN_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_RUN_PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "1") not in ("0", "false", "no")

    print(f"\n  PCRAP Dev Server starting on http://{host}:{port}")
    print(f"  Environment : {_config_name}")
    print(f"  Debug mode  : {'ON' if debug else 'OFF'}")
    print(f"  Health check: http://localhost:{port}/health\n")

    app.run(host=host, port=port, debug=debug, use_reloader=debug)
