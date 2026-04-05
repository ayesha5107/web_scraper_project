"""
scheduler/scheduler.py
─────────────────────────────────────────────────────────────────
Lightweight job scheduler using the `schedule` library.
Demonstrates:
  • Cron-style recurring jobs
  • Job chaining (scrape → clean → store → export)
  • Error isolation per job
  • Graceful shutdown on SIGINT/SIGTERM

Run with:  python scheduler/scheduler.py
"""
from __future__ import annotations

import signal
import sys
import time

import schedule

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import os

from logger import get_logger
from scraper.quotes_scraper import QuotesScraper
from scraper.books_scraper import BooksScraper
from scraper.data_processor import DataProcessor
from database.db_manager import SQLDatabase

log = get_logger("scheduler")
db  = SQLDatabase("sqlite")

_running = True


# ── Jobs ──────────────────────────────────────────────────────────────────────

def scrape_quotes_job(max_pages: int = 3) -> None:
    log.info("⏰ Job started: quotes")
    try:
        records = QuotesScraper(max_pages=max_pages).run()
        dp = DataProcessor(records).clean().extract_word_count()
        dp.export_all("quotes")
        db.save_quotes(dp.df.to_dict("records"))
        log.success(f"Job done: quotes | {len(records)} records saved.")
    except Exception as exc:
        log.error(f"quotes job failed: {exc}")


def scrape_books_job(max_pages: int = 3) -> None:
    log.info("⏰ Job started: books")
    try:
        records = BooksScraper(max_pages=max_pages).run()
        dp = DataProcessor(records).clean()
        dp.export_all("books")
        db.save_books(dp.df.to_dict("records"))
        log.success(f"Job done: books | {len(records)} records saved.")
    except Exception as exc:
        log.error(f"books job failed: {exc}")


def health_check_job() -> None:
    try:
        qc = db.count("quotes")
        bc = db.count("books")
        log.info(f"💓 Health: quotes={qc}, books={bc}")
    except Exception as exc:
        log.error(f"Health check failed: {exc}")


# ── Signal Handling ───────────────────────────────────────────────────────────

def _shutdown(signum, frame):
    global _running
    log.info(f"Received signal {signum} – shutting down scheduler.")
    _running = False


signal.signal(signal.SIGINT,  _shutdown)
signal.signal(signal.SIGTERM, _shutdown)


# ── Schedule Definition ───────────────────────────────────────────────────────

def setup_schedule() -> None:
    # Quotes: every 6 hours
    schedule.every(6).hours.do(scrape_quotes_job, max_pages=5)
    # Books: every 12 hours
    schedule.every(12).hours.do(scrape_books_job, max_pages=5)
    # Health check: every 30 minutes
    schedule.every(30).minutes.do(health_check_job)

    log.info("Schedule configured:")
    for job in schedule.jobs:
        log.info(f"  • {job}")


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    log.info("Scheduler starting…")
    setup_schedule()

    # Run all jobs immediately on start
    log.info("Running all jobs immediately on start…")
    scrape_quotes_job(max_pages=2)
    scrape_books_job(max_pages=2)

    log.info("Entering scheduler loop. Press Ctrl+C to exit.")
    while _running:
        schedule.run_pending()
        time.sleep(60)

    log.info("Scheduler stopped.")
