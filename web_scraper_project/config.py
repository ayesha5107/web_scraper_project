"""
config.py – Centralised settings loaded from environment / .env
"""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# ── Application ────────────────────────────────────────────────────────────────
APP_ENV: str        = os.getenv("APP_ENV", "development")
LOG_LEVEL: str      = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: str       = os.getenv("LOG_FILE", str(BASE_DIR / "logs" / "scraper.log"))

# ── Database ───────────────────────────────────────────────────────────────────
POSTGRES_HOST: str  = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT: int  = int(os.getenv("POSTGRES_PORT", 5432))
POSTGRES_DB: str    = os.getenv("POSTGRES_DB", "scraper_db")
POSTGRES_USER: str  = os.getenv("POSTGRES_USER", "scraper_user")
POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "password")

POSTGRES_URL: str = (
    f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)

MONGO_URI: str      = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB: str       = os.getenv("MONGO_DB", "scraper_db")
SQLITE_PATH: str    = os.getenv("SQLITE_PATH", str(BASE_DIR / "data" / "scraper.db"))

# ── Proxy / Anti-Bot ──────────────────────────────────────────────────────────
SCRAPERAPI_KEY: str = os.getenv("SCRAPERAPI_KEY", "")
BRIGHTDATA_USER: str = os.getenv("BRIGHTDATA_USER", "")
BRIGHTDATA_PASSWORD: str = os.getenv("BRIGHTDATA_PASSWORD", "")
BRIGHTDATA_HOST: str = os.getenv("BRIGHTDATA_HOST", "brd.superproxy.io")
BRIGHTDATA_PORT: int = int(os.getenv("BRIGHTDATA_PORT", 22225))

# ── API ───────────────────────────────────────────────────────────────────────
API_HOST: str       = os.getenv("API_HOST", "0.0.0.0")
API_PORT: int       = int(os.getenv("API_PORT", 8000))

# ── Scraper Settings ──────────────────────────────────────────────────────────
REQUEST_DELAY_MIN: float = float(os.getenv("REQUEST_DELAY_MIN", 1))
REQUEST_DELAY_MAX: float = float(os.getenv("REQUEST_DELAY_MAX", 3))
MAX_RETRIES: int    = int(os.getenv("MAX_RETRIES", 3))
TIMEOUT: int        = int(os.getenv("TIMEOUT", 30))
CONCURRENT_REQUESTS: int = int(os.getenv("CONCURRENT_REQUESTS", 5))

# ── Data Paths ────────────────────────────────────────────────────────────────
DATA_DIR: Path      = BASE_DIR / "data"
CSV_DIR: Path       = DATA_DIR / "csv"
JSON_DIR: Path      = DATA_DIR / "json"
PARQUET_DIR: Path   = DATA_DIR / "parquet"

for d in (DATA_DIR, CSV_DIR, JSON_DIR, PARQUET_DIR, BASE_DIR / "logs"):
    d.mkdir(parents=True, exist_ok=True)
