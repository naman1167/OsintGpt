# Production Dockerfile for OsintGpt
FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    PORT=8000

# Install runtime system packages for OSINT adapters (Tesseract OCR, ExifTool, curl, certs)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libimage-exiftool-perl \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Create non-root system user and group
RUN groupadd -g 1000 osintgpt && \
    useradd -u 1000 -g osintgpt -s /bin/bash -m osintgpt

WORKDIR /app

# Install synced Python dependencies first for clean build layer caching
COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir --no-deps .

# Copy application source code and knowledge base
COPY app/ app/
COPY knowledge/ knowledge/

# Prepare persistent data directory with non-root ownership
RUN mkdir -p /app/data && chown -R osintgpt:osintgpt /app

USER osintgpt

EXPOSE 8000

# Dynamic-port healthcheck compatible with Railway, Render, Fly.io, and Docker Compose
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS "http://localhost:${PORT:-8000}/api/health" || exit 1

VOLUME ["/app/data"]

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
