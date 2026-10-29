FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/root/.local/bin:$PATH"

# Install system dependencies & ExifTool
RUN apt-get update && apt-get install -y --no-install-recommends \
    libimage-exiftool-perl \
    curl \
    git \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Install pinned OSINT local tools
RUN pip install --no-cache-dir \
    sherlock-project==0.15.0 \
    maigret==0.4.4

WORKDIR /app

# Install Python backend dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source code
COPY app ./app

# Create upload & data directories
RUN mkdir -p /app/data /app/uploads

EXPOSE 8000

# Bind exclusively to 127.0.0.1 by default (or container internal 0.0.0.0 for Docker network)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
