"""
scraper/async_scraper.py
─────────────────────────────────────────────────────────────────
Async scraper using asyncio + aiohttp.
Demonstrates:
  • Concurrent HTTP requests with semaphore throttling
  • Async context manager pattern
  • Gathering results from multiple URLs simultaneously
"""
from __future__ import annotations

import asyncio
import random
from typing import Callable, Awaitable, Any

import aiohttp
from bs4 import BeautifulSoup

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import config
from logger import get_logger

log = get_logger("async_scraper")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Firefox/123.0",
]


class AsyncScraper:
    """
    Async scraper that fetches multiple URLs concurrently.

    Usage::

        async def my_parser(html: str, url: str) -> list[dict]:
            soup = BeautifulSoup(html, "lxml")
            return [{"title": soup.title.string, "url": url}]

        scraper = AsyncScraper(concurrency=5)
        results = asyncio.run(scraper.scrape_many(urls, my_parser))
    """

    def __init__(self, concurrency: int = config.CONCURRENT_REQUESTS):
        self.concurrency = concurrency
        self._semaphore: asyncio.Semaphore | None = None

    async def _fetch(self, session: aiohttp.ClientSession, url: str) -> str:
        """Fetch a single URL with rate limiting."""
        await asyncio.sleep(random.uniform(config.REQUEST_DELAY_MIN, config.REQUEST_DELAY_MAX))
        headers = {"User-Agent": random.choice(USER_AGENTS)}
        async with self._semaphore:
            log.info(f"Async GET → {url}")
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=config.TIMEOUT)) as resp:
                resp.raise_for_status()
                text = await resp.text()
                log.debug(f"  ↳ {resp.status} ({len(text)} chars)")
                return text

    async def _safe_fetch(self, session: aiohttp.ClientSession, url: str) -> tuple[str, str]:
        """Returns (url, html_or_empty) – never raises."""
        try:
            html = await self._fetch(session, url)
            return url, html
        except Exception as exc:
            log.error(f"Failed {url}: {exc}")
            return url, ""

    async def scrape_many(
        self,
        urls: list[str],
        parser: Callable[[str, str], Awaitable[list[dict]]],
    ) -> list[dict]:
        """
        Concurrently fetch all URLs and apply ``parser(html, url)`` to each.
        Returns a flat list of all parsed records.
        """
        self._semaphore = asyncio.Semaphore(self.concurrency)
        all_results: list[dict] = []

        async with aiohttp.ClientSession() as session:
            tasks = [self._safe_fetch(session, url) for url in urls]
            responses = await asyncio.gather(*tasks)

        for url, html in responses:
            if html:
                try:
                    records = await parser(html, url)
                    all_results.extend(records)
                except Exception as exc:
                    log.error(f"Parser failed for {url}: {exc}")

        log.success(f"Async scrape complete. Total records: {len(all_results)}")
        return all_results


# ── Demo parser ────────────────────────────────────────────────────────────────

async def demo_parser(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    quotes = []
    for q in soup.select("div.quote"):
        text   = q.select_one("span.text")
        author = q.select_one("small.author")
        if text and author:
            quotes.append({
                "text":   text.get_text(strip=True),
                "author": author.get_text(strip=True),
                "url":    url,
            })
    return quotes


if __name__ == "__main__":
    urls = [f"https://quotes.toscrape.com/page/{i}/" for i in range(1, 4)]
    scraper = AsyncScraper(concurrency=3)
    results = asyncio.run(scraper.scrape_many(urls, demo_parser))
    for r in results[:5]:
        print(r)
