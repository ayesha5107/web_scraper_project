"""
scraper/base_scraper.py
─────────────────────────────────────────────────────────────────
Base HTTP scraper with:
  • Rotating User-Agents
  • Proxy support (BrightData / ScraperAPI)
  • Tenacity retry logic
  • Rate-limiting / random delays
  • Session management
  • Structured logging
"""
from __future__ import annotations

import random
import time
from typing import Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
try:
    from tenacity import (
        retry,
        stop_after_attempt,
        wait_exponential,
        retry_if_exception_type,
        before_sleep_log,
    )
    _HAS_TENACITY = True
except ImportError:
    _HAS_TENACITY = False
    # Provide no-op decorator when tenacity not installed
    def retry(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator
    stop_after_attempt = wait_exponential = retry_if_exception_type = lambda *a, **kw: None

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import config
from logger import get_logger

log = get_logger("base_scraper")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
]


class BaseScraper:
    """
    Foundation class for all scrapers.
    Subclass and implement ``parse()`` and ``run()``.
    """

    def __init__(
        self,
        use_proxy: bool = False,
        proxy_type: str = "scraperapi",   # "scraperapi" | "brightdata"
        use_sqlite: bool = True,
    ):
        self.session = requests.Session()
        self.use_proxy = use_proxy
        self.proxy_type = proxy_type
        self._configure_session()
        log.info(f"BaseScraper initialised | proxy={use_proxy}")

    # ── Session Setup ──────────────────────────────────────────────────────────

    def _configure_session(self) -> None:
        self.session.headers.update(self._random_headers())
        if self.use_proxy:
            self.session.proxies = self._build_proxies()

    def _random_headers(self) -> dict:
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }

    def _build_proxies(self) -> dict:
        if self.proxy_type == "scraperapi" and config.SCRAPERAPI_KEY:
            proxy = f"http://scraperapi:{config.SCRAPERAPI_KEY}@proxy-server.scraperapi.com:8001"
            return {"http": proxy, "https": proxy}
        if self.proxy_type == "brightdata" and config.BRIGHTDATA_USER:
            proxy = (
                f"http://{config.BRIGHTDATA_USER}:{config.BRIGHTDATA_PASSWORD}"
                f"@{config.BRIGHTDATA_HOST}:{config.BRIGHTDATA_PORT}"
            )
            return {"http": proxy, "https": proxy}
        log.warning("Proxy requested but credentials missing – running without proxy.")
        return {}

    # ── Core Request (with retry) ──────────────────────────────────────────────

    @retry(
        stop=stop_after_attempt(config.MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.RequestException, ConnectionError)),
        reraise=True,
    )
    def get(self, url: str, **kwargs) -> requests.Response:
        """GET with rotating UA, delay, and retry."""
        self.session.headers.update({"User-Agent": random.choice(USER_AGENTS)})
        delay = random.uniform(config.REQUEST_DELAY_MIN, config.REQUEST_DELAY_MAX)
        log.debug(f"Sleeping {delay:.2f}s before request")
        time.sleep(delay)
        log.info(f"GET → {url}")
        resp = self.session.get(url, timeout=config.TIMEOUT, **kwargs)
        resp.raise_for_status()
        log.info(f"  ↳ {resp.status_code} ({len(resp.content)} bytes)")
        return resp

    # ── HTML Helpers ───────────────────────────────────────────────────────────

    def soup(self, url: str, parser: str = "lxml", **kwargs) -> BeautifulSoup:
        """Return a BeautifulSoup object for the URL."""
        resp = self.get(url, **kwargs)
        return BeautifulSoup(resp.text, parser)

    def absolute_url(self, base: str, href: str) -> str:
        return urljoin(base, href)

    # ── Hooks for subclasses ───────────────────────────────────────────────────

    def parse(self, soup: BeautifulSoup, url: str) -> list[dict]:
        """Override in subclasses to extract data from a page."""
        raise NotImplementedError

    def run(self) -> list[dict]:
        """Override in subclasses to orchestrate the crawl."""
        raise NotImplementedError
