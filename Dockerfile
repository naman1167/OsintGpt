# Multi-stage Dockerfile for FraudTrace OSINT Agent (MVP)
FROM python:3.13-slim AS base

# Install runtime system packages for OSINT adapters (Tesseract OCR, ExifTool, curl)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libimage-exiftool-perl \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root system user and group
RUN groupadd -g 1000 fraudtrace && \
    useradd -u 1000 -g fraudtrace -s /bin/bash -m fraudtrace

WORKDIR /app

# Install Python package dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

# Copy application source code
COPY app/ app/
COPY templates/ templates/ 2>/dev/null || true

# Prepare persistent data directory with non-root ownership
RUN mkdir -p /app/data && chown -R fraudtrace:fraudtrace /app

USER fraudtrace

EXPOSE 8000

# Healthcheck checking /api/health endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

VOLUME ["/app/data"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
