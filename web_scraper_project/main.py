"""
main.py
─────────────────────────────────────────────────────────────────
Project entry point. Provides a CLI to run any part of the system:

  python main.py scrape  quotes   --pages 5
  python main.py scrape  books    --pages 3 --min-rating 4
  python main.py api
  python main.py dashboard
  python main.py schedule
  python main.py full              # scrape + store + export (all-in-one)
"""
from __future__ import annotations

import argparse
import sys

from logger import get_logger

log = get_logger("main")


# ── Subcommands ───────────────────────────────────────────────────────────────

def cmd_scrape(args: argparse.Namespace) -> None:
    from scraper.data_processor import DataProcessor
    from database.db_manager import SQLDatabase

    db = SQLDatabase("sqlite")

    if args.target == "quotes":
        from scraper.quotes_scraper import QuotesScraper
        log.info(f"Starting QuotesScraper | pages={args.pages}")
        records = QuotesScraper(
            max_pages=args.pages,
            use_proxy=args.proxy,
        ).run()
        dp = DataProcessor(records).clean().extract_word_count().extract_tag_list()
        paths = dp.export_all("quotes")
        saved = db.save_quotes(dp.df.to_dict("records"))
        stats = dp.statistics()

    elif args.target == "books":
        from scraper.books_scraper import BooksScraper
        log.info(f"Starting BooksScraper | pages={args.pages} min_rating={args.min_rating}")
        records = BooksScraper(
            max_pages=args.pages,
            min_rating=args.min_rating,
        ).run()
        dp = DataProcessor(records).clean()
        paths = dp.export_all("books")
        saved = db.save_books(dp.df.to_dict("records"))
        stats = dp.statistics()

    else:
        log.error(f"Unknown scrape target: {args.target}")
        sys.exit(1)

    print("\n" + "═" * 50)
    print(f"  ✅ Scrape complete")
    print(f"     Records : {stats['total_records']}")
    print(f"     Saved DB: {saved}")
    for fmt, path in paths.items():
        print(f"     {fmt.upper():8}: {path}")
    print("═" * 50 + "\n")


def cmd_full(args: argparse.Namespace) -> None:
    """Full pipeline: quotes + books."""
    log.info("Running full pipeline (quotes + books)…")
    for target in ["quotes", "books"]:
        ns = argparse.Namespace(
            target=target, pages=args.pages,
            proxy=False, min_rating=1
        )
        cmd_scrape(ns)
    log.success("Full pipeline complete.")


def cmd_api(_args: argparse.Namespace) -> None:
    import uvicorn
    import config
    log.info(f"Starting API on {config.API_HOST}:{config.API_PORT}")
    uvicorn.run(
        "api.main:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=True,
    )


def cmd_dashboard(_args: argparse.Namespace) -> None:
    import subprocess, sys
    log.info("Launching Streamlit dashboard…")
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "dashboard/app.py",
        "--server.port", "8501",
    ])


def cmd_schedule(_args: argparse.Namespace) -> None:
    log.info("Starting scheduler…")
    import runpy
    runpy.run_path("scheduler/scheduler.py", run_name="__main__")


def cmd_test(_args: argparse.Namespace) -> None:
    import subprocess, sys
    result = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-v"])
    sys.exit(result.returncode)


# ── CLI ───────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="web-scraper",
        description="🕷️  Web Scraper Project – CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # scrape
    p_scrape = sub.add_parser("scrape", help="Run a scraper")
    p_scrape.add_argument("target", choices=["quotes", "books"])
    p_scrape.add_argument("--pages",      type=int,  default=3, help="Max pages to scrape")
    p_scrape.add_argument("--proxy",      action="store_true",  help="Use proxy")
    p_scrape.add_argument("--min-rating", type=int,  default=1, help="Min rating (books only)")
    p_scrape.set_defaults(func=cmd_scrape)

    # full
    p_full = sub.add_parser("full", help="Run full pipeline (quotes + books)")
    p_full.add_argument("--pages", type=int, default=3)
    p_full.set_defaults(func=cmd_full)

    # api
    p_api = sub.add_parser("api", help="Start FastAPI server")
    p_api.set_defaults(func=cmd_api)

    # dashboard
    p_dash = sub.add_parser("dashboard", help="Launch Streamlit dashboard")
    p_dash.set_defaults(func=cmd_dashboard)

    # schedule
    p_sched = sub.add_parser("schedule", help="Start scheduler")
    p_sched.set_defaults(func=cmd_schedule)

    # test
    p_test = sub.add_parser("test", help="Run pytest suite")
    p_test.set_defaults(func=cmd_test)

    return parser


if __name__ == "__main__":
    parser = build_parser()
    args   = parser.parse_args()
    args.func(args)
