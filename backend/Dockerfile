# ============================================================
# Privacy Compliance & Risk Assessment Platform
# Backend Dockerfile — Multi-stage (no virtualenv)
# Base: python:3.11-slim-bookworm (Debian 12 — stable names)
# ============================================================
#
# Stages:
#   development — installs all deps, hot-reload Flask server
#   builder     — installs production deps only
#   production  — slim runtime, non-root user, Gunicorn
#
# Build targets (run from project root):
#   docker build --target development -t pcarp:dev  -f backend/Dockerfile .
#   docker build --target production  -t pcarp:prod -f backend/Dockerfile .
# ============================================================

# ----------------------------------------------------------
# Stage 1: development
# Single self-contained stage: installs OS build deps, pip
# installs everything, then removes the compilers in the
# same RUN layer so they don't inflate the final image.
# ----------------------------------------------------------
FROM python:3.11-slim-bookworm AS development

LABEL org.opencontainers.image.title="PCARP Backend (dev)" \
      org.opencontainers.image.version="1.0.0"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_ENV=development \
    FLASK_DEBUG=1

# Install OS runtime libs + temporary build tools in one layer,
# then purge the compilers after pip install completes.
#
# Runtime libs needed by:
#   cryptography / cffi   → libssl3, libffi8
#   Pillow                → libjpeg62-turbo, zlib1g
#   WeasyPrint            → libcairo2, libpango-1.0-0, libpangocairo-1.0-0,
#                           libgdk-pixbuf-2.0-0, libfontconfig1
#   health-check          → curl
#
# Build tools needed only during pip install:
#   gcc, libssl-dev, libffi-dev, libjpeg-dev, zlib1g-dev
#
# PyMySQL is pure-Python → no C MySQL client needed.
COPY requirements.txt requirements-dev.txt ./

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        # Runtime libraries
        libssl3 \
        libffi8 \
        libjpeg62-turbo \
        zlib1g \
        libcairo2 \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libgdk-pixbuf-2.0-0 \
        libfontconfig1 \
        curl \
        # Build tools (purged after pip install)
        gcc \
        libssl-dev \
        libffi-dev \
        libjpeg-dev \
        zlib1g-dev \
    && pip install --upgrade pip \
    && pip install -r requirements.txt \
    && pip install -r requirements-dev.txt \
    && apt-get purge -y --auto-remove gcc libssl-dev libffi-dev libjpeg-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/* /root/.cache/pip

WORKDIR /app
COPY . .

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=25s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

CMD ["python", "backend/run.py"]


# ----------------------------------------------------------
# Stage 2: builder
# Installs production deps only (no dev extras).
# Compilers are purged after install — same pattern.
# ----------------------------------------------------------
FROM python:3.11-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY requirements.txt ./

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libssl3 \
        libffi8 \
        libjpeg62-turbo \
        zlib1g \
        gcc \
        libssl-dev \
        libffi-dev \
        libjpeg-dev \
        zlib1g-dev \
    && pip install --upgrade pip \
    && pip install -r requirements.txt \
    && apt-get purge -y --auto-remove gcc libssl-dev libffi-dev libjpeg-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/* /root/.cache/pip


# ----------------------------------------------------------
# Stage 3: production
# Copies installed packages from builder; no compiler,
# no dev deps, non-root user (UID 1001).
# ----------------------------------------------------------
FROM python:3.11-slim-bookworm AS production

LABEL org.opencontainers.image.title="PCARP Backend (production)" \
      org.opencontainers.image.version="1.0.0"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    FLASK_DEBUG=0

# Minimal runtime libs only (no build tools)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libssl3 \
        libffi8 \
        libjpeg62-turbo \
        zlib1g \
        libcairo2 \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libgdk-pixbuf-2.0-0 \
        libfontconfig1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder (no compilers carried over)
COPY --from=builder /usr/local/lib/python3.11/site-packages \
                    /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin \
                    /usr/local/bin

# Non-root user for security (UID 1001)
RUN groupadd --system --gid 1001 appgroup \
    && useradd --system --uid 1001 --gid appgroup --no-create-home appuser

WORKDIR /app
COPY --chown=appuser:appgroup . .

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["gunicorn", \
     "--workers", "4", \
     "--worker-class", "gevent", \
     "--worker-connections", "1000", \
     "--bind", "0.0.0.0:8000", \
     "--timeout", "120", \
     "--keepalive", "5", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "backend.run:app"]
