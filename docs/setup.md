# FraudTrace OSINT Agent — Setup & Installation Guide

## 1. Quickstart (Local Development)

### Prerequisites
- Python 3.12 or 3.13
- Git
- (Optional for OCR / EXIF extraction): `tesseract-ocr`, `libimage-exiftool-perl`

### Installation Steps
```bash
# Clone repository
git clone <repo-url>
cd Osint_Gpt

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies in editable mode
pip install -e .

# Copy environment example (defaults to safe local mock/manual mode)
cp .env.example .env

# Run FastAPI / Uvicorn server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open your browser at `http://127.0.0.1:8000/`.

---

## 2. Docker Deployment

### Run via Docker Compose
```bash
# Build and start container
docker compose up -d

# Check health
curl http://127.0.0.1:8000/api/health

# Stop container
docker compose down
```

---

## 3. Configuration Modes

| Variable | Default | Description |
|---|---|---|
| `SEARCH_PROVIDER` | `manual` | Search provider (`manual`, `mock`, `google_cse`) |
| `ENABLE_OPTIONAL_TOOLS` | `false` | Master toggle for cloud OSINT APIs |
| `RETENTION_DAYS` | `30` | Auto-purge retention days for investigation data |
| `MAX_QUERIES_PER_RUN` | `10` | Hard cap on queries per investigation run |
| `ALLOW_BILLABLE_SERVICES` | `false` | Disables automated billing services |
