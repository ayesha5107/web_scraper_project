"""
scraper/quotes_scraper.py
─────────────────────────────────────────────────────────────────
Concrete scraper: quotes.toscrape.com
Demonstrates:
  • Pagination crawling
  • CSS selector extraction
  • Author detail crawling (nested requests)
  • Multi-page data aggregation
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from bs4 import BeautifulSoup
from scraper.base_scraper import BaseScraper
from logger import get_logger

log = get_logger("quotes_scraper")

BASE_URL = "https://quotes.toscrape.com"


class QuotesScraper(BaseScraper):
    """Scrapes all quotes + author bios from quotes.toscrape.com."""

    def __init__(self, max_pages: int = 5, **kwargs):
        super().__init__(**kwargs)
        self.max_pages = max_pages

    # ── Page Parser ───────────────────────────────────────────────────────────

    def parse(self, soup: BeautifulSoup, url: str) -> list[dict]:
        quotes = []
        for q in soup.select("div.quote"):
            text   = q.select_one("span.text").get_text(strip=True)
            author = q.select_one("small.author").get_text(strip=True)
            tags   = [t.get_text(strip=True) for t in q.select("a.tag")]
            author_href = q.select_one("a[href*='/author/']")["href"]
            quotes.append({
                "text": text,
                "author": author,
                "tags": ", ".join(tags),
                "author_url": self.absolute_url(BASE_URL, author_href),
                "source_url": url,
            })
        log.info(f"  ↳ Parsed {len(quotes)} quotes")
        return quotes

    def _parse_author(self, author_url: str) -> dict:
        """Scrape an author detail page."""
        try:
            soup = self.soup(author_url)
            name  = soup.select_one("h3.author-title").get_text(strip=True)
            born  = soup.select_one("span.author-born-date")
            bornloc = soup.select_one("span.author-born-location")
            desc  = soup.select_one("div.author-description")
            return {
                "name":        name,
                "born_date":   born.get_text(strip=True)   if born    else "",
                "born_location": bornloc.get_text(strip=True) if bornloc else "",
                "description": desc.get_text(strip=True)   if desc    else "",
            }
        except Exception as exc:
            log.warning(f"Author scrape failed for {author_url}: {exc}")
            return {}

    # ── Orchestrator ──────────────────────────────────────────────────────────

    def run(self) -> list[dict]:
        all_quotes: list[dict] = []
        seen_authors: dict[str, dict] = {}
        page = 1

        while page <= self.max_pages:
            url  = f"{BASE_URL}/page/{page}/"
            log.info(f"Scraping page {page} → {url}")
            try:
                soup  = self.soup(url)
                items = self.parse(soup, url)
                if not items:
                    log.info("No more quotes found – stopping pagination.")
                    break

                # Enrich with author details
                for item in items:
                    aurl = item["author_url"]
                    if aurl not in seen_authors:
                        seen_authors[aurl] = self._parse_author(aurl)
                    author_info = seen_authors[aurl]
                    item.update({
                        "born_date":     author_info.get("born_date", ""),
                        "born_location": author_info.get("born_location", ""),
                        "bio_snippet":   author_info.get("description", "")[:200],
                    })

                all_quotes.extend(items)
                log.info(f"Total quotes so far: {len(all_quotes)}")

                # Check for next page
                next_btn = soup.select_one("li.next > a")
                if not next_btn:
                    log.info("Last page reached.")
                    break
                page += 1

            except Exception as exc:
                log.error(f"Failed on page {page}: {exc}")
                break

        log.success(f"Scraping complete. Total quotes: {len(all_quotes)}")
        return all_quotes
