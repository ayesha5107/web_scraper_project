"""
api/main.py
─────────────────────────────────────────────────────────────────
FastAPI application that serves scraped data via REST endpoints.
Demonstrates:
  • CRUD endpoints
  • Query parameters & filtering
  • Pydantic response models
  • Background task scraping trigger
  • OpenAPI docs at /docs
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime

import config
from logger import get_logger
from database.db_manager import SQLDatabase

log = get_logger("api")

# ── Pydantic Models ───────────────────────────────────────────────────────────

class QuoteOut(BaseModel):
    id: Optional[int]   = None
    text: str
    author: str
    tags: str           = ""
    born_date: str      = ""
    born_location: str  = ""
    source_url: str     = ""
    scraped_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BookOut(BaseModel):
    id: Optional[int]   = None
    title: str
    rating: int         = 0
    price_gbp: float    = 0.0
    availability: str   = ""
    detail_url: str     = ""
    scraped_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ScrapeRequest(BaseModel):
    scraper: str        = "quotes"   # "quotes" | "books"
    max_pages: int      = 3
    use_proxy: bool     = False


class StatusResponse(BaseModel):
    status: str
    quotes_count: int
    books_count: int
    timestamp: str


# ── App Setup ─────────────────────────────────────────────────────────────────

db = SQLDatabase("sqlite")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("API starting up…")
    yield
    log.info("API shutting down.")


app = FastAPI(
    title="Web Scraper API",
    description="REST API serving scraped quotes & books data.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Background Task ───────────────────────────────────────────────────────────

def _run_scrape(req: ScrapeRequest) -> None:
    """Runs in background thread – triggered by /scrape endpoint."""
    log.info(f"Background scrape started | scraper={req.scraper}")
    try:
        if req.scraper == "quotes":
            from scraper.quotes_scraper import QuotesScraper
            from scraper.data_processor import DataProcessor
            scraper = QuotesScraper(max_pages=req.max_pages, use_proxy=req.use_proxy)
            records = scraper.run()
            dp = DataProcessor(records).clean().extract_word_count()
            dp.export_all("quotes")
            db.save_quotes(dp.df.to_dict("records"))
        elif req.scraper == "books":
            from scraper.books_scraper import BooksScraper
            from scraper.data_processor import DataProcessor
            scraper = BooksScraper(max_pages=req.max_pages)
            records = scraper.run()
            dp = DataProcessor(records).clean()
            dp.export_all("books")
            db.save_books(dp.df.to_dict("records"))
    except Exception as exc:
        log.error(f"Background scrape failed: {exc}")


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {"message": "Web Scraper API is running 🚀", "docs": "/docs"}


@app.get("/status", response_model=StatusResponse, tags=["Health"])
def status():
    try:
        qc = db.count("quotes")
        bc = db.count("books")
    except Exception:
        qc = bc = 0
    return StatusResponse(
        status="ok",
        quotes_count=qc,
        books_count=bc,
        timestamp=datetime.utcnow().isoformat(),
    )


@app.get("/quotes", tags=["Quotes"])
def get_quotes(
    author: Optional[str] = Query(None, description="Filter by author name (partial match)"),
    tag:    Optional[str] = Query(None, description="Filter by tag"),
    limit:  int           = Query(50, ge=1, le=500),
    offset: int           = Query(0, ge=0),
):
    rows = db.fetch_all("quotes")
    if author:
        rows = [r for r in rows if author.lower() in str(r.get("author", "")).lower()]
    if tag:
        rows = [r for r in rows if tag.lower() in str(r.get("tags", "")).lower()]
    total = len(rows)
    return {"total": total, "limit": limit, "offset": offset, "data": rows[offset: offset + limit]}


@app.get("/quotes/{quote_id}", tags=["Quotes"])
def get_quote(quote_id: int):
    rows = db.fetch_all("quotes")
    match = next((r for r in rows if r.get("id") == quote_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Quote not found")
    return match


@app.get("/books", tags=["Books"])
def get_books(
    min_rating: int           = Query(1, ge=1, le=5),
    max_price:  Optional[float] = Query(None),
    limit:      int           = Query(50, ge=1, le=500),
    offset:     int           = Query(0, ge=0),
):
    rows = db.fetch_all("books")
    rows = [r for r in rows if (r.get("rating") or 0) >= min_rating]
    if max_price is not None:
        rows = [r for r in rows if (r.get("price_gbp") or 0) <= max_price]
    total = len(rows)
    return {"total": total, "limit": limit, "offset": offset, "data": rows[offset: offset + limit]}


@app.post("/scrape", tags=["Scraper"])
def trigger_scrape(req: ScrapeRequest, background_tasks: BackgroundTasks):
    """Trigger a scraping job in the background."""
    background_tasks.add_task(_run_scrape, req)
    return {
        "message":  f"Scraping '{req.scraper}' started in background.",
        "max_pages": req.max_pages,
    }


@app.delete("/data/{table}", tags=["Admin"])
def clear_table(table: str):
    """Clear all rows from a table (admin use)."""
    allowed = {"quotes", "books"}
    if table not in allowed:
        raise HTTPException(status_code=400, detail=f"Unknown table '{table}'")
    from sqlalchemy import text
    with db.engine.begin() as conn:
        conn.execute(text(f"DELETE FROM {table}"))
    return {"message": f"Cleared table '{table}'"}
