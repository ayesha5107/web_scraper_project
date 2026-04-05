"""
scraper/books_scraper.py
─────────────────────────────────────────────────────────────────
Concrete scraper: books.toscrape.com
Demonstrates:
  • XPath-style CSS extraction
  • Rating parsing (word → number)
  • Price / availability extraction
  • Category filtering
"""
from __future__ import annotations

import re
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from bs4 import BeautifulSoup
from scraper.base_scraper import BaseScraper
from logger import get_logger

log = get_logger("books_scraper")

BASE_URL = "https://books.toscrape.com"
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


class BooksScraper(BaseScraper):
    """Scrapes book listings from books.toscrape.com."""

    def __init__(self, max_pages: int = 5, min_rating: int = 1, **kwargs):
        super().__init__(**kwargs)
        self.max_pages = max_pages
        self.min_rating = min_rating

    # ── Price helper ──────────────────────────────────────────────────────────

    @staticmethod
    def _clean_price(raw: str) -> float:
        match = re.search(r"[\d.]+", raw)
        return float(match.group()) if match else 0.0

    # ── Parser ────────────────────────────────────────────────────────────────

    def parse(self, soup: BeautifulSoup, url: str) -> list[dict]:
        books = []
        for article in soup.select("article.product_pod"):
            title_tag = article.select_one("h3 > a")
            title = title_tag["title"] if title_tag else "N/A"
            href  = title_tag["href"] if title_tag else ""

            rating_tag = article.select_one("p.star-rating")
            rating_word = rating_tag["class"][1] if rating_tag else "Zero"
            rating = RATING_MAP.get(rating_word, 0)

            if rating < self.min_rating:
                continue

            price_tag  = article.select_one("p.price_color")
            price      = self._clean_price(price_tag.get_text()) if price_tag else 0.0

            avail_tag  = article.select_one("p.availability")
            available  = avail_tag.get_text(strip=True) if avail_tag else "Unknown"

            books.append({
                "title":       title,
                "rating":      rating,
                "price_gbp":   price,
                "availability": available,
                "detail_url":  f"{BASE_URL}/catalogue/{href.lstrip('../')}",
                "source_url":  url,
            })
        log.info(f"  ↳ Parsed {len(books)} books (min_rating={self.min_rating})")
        return books

    # ── Orchestrator ──────────────────────────────────────────────────────────

    def run(self) -> list[dict]:
        all_books: list[dict] = []
        page = 1

        while page <= self.max_pages:
            url = (
                f"{BASE_URL}/catalogue/page-{page}.html"
                if page > 1 else f"{BASE_URL}/catalogue/page-1.html"
            )
            log.info(f"Scraping page {page}")
            try:
                soup  = self.soup(url)
                items = self.parse(soup, url)
                if not items and page == 1:
                    log.error("No books found on first page – check selectors.")
                    break
                all_books.extend(items)
                next_btn = soup.select_one("li.next > a")
                if not next_btn:
                    break
                page += 1
            except Exception as exc:
                log.error(f"Page {page} failed: {exc}")
                break

        log.success(f"Done. Total books scraped: {len(all_books)}")
        return all_books
