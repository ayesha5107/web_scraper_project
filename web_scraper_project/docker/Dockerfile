# ── Stage 1: Base ─────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System dependencies (Chrome for Selenium)
RUN apt-get update && apt-get install -y --no-install-recommends \
        wget gnupg curl unzip \
        chromium chromium-driver \
        libglib2.0-0 libnss3 libgconf-2-4 libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*

ENV CHROME_BIN=/usr/bin/chromium \
    CHROMEDRIVER_PATH=/usr/bin/chromedriver

# ── Stage 2: Dependencies ──────────────────────────────────────────────────────
FROM base AS deps

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# ── Stage 3: Application ──────────────────────────────────────────────────────
FROM deps AS app

COPY . .

# Create necessary directories
RUN mkdir -p logs data/csv data/json data/parquet

# Default: run the API
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
