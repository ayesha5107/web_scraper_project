"""
scraper/selenium_scraper.py
─────────────────────────────────────────────────────────────────
Selenium-based scraper for JavaScript-rendered pages.
Demonstrates:
  • Headless Chrome setup
  • Explicit waits (WebDriverWait)
  • Scroll-to-load-more pattern
  • Screenshot capture
"""
from __future__ import annotations

import time
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import config
from logger import get_logger

log = get_logger("selenium_scraper")


class SeleniumScraper:
    """
    Selenium scraper for JS-heavy pages.
    Uses headless Chrome via ChromeDriver.

    Usage::

        with SeleniumScraper() as scraper:
            data = scraper.scrape_js_page("https://example.com")
    """

    def __init__(
        self,
        headless: bool = True,
        window_size: tuple[int, int] = (1920, 1080),
        implicit_wait: int = 10,
    ):
        self.headless = headless
        self.window_size = window_size
        self.implicit_wait = implicit_wait
        self.driver: Optional[webdriver.Chrome] = None

    # ── Context Manager ───────────────────────────────────────────────────────

    def __enter__(self) -> "SeleniumScraper":
        self.driver = self._build_driver()
        return self

    def __exit__(self, *_) -> None:
        if self.driver:
            self.driver.quit()
            log.info("WebDriver closed.")

    # ── Driver Setup ──────────────────────────────────────────────────────────

    def _build_driver(self) -> webdriver.Chrome:
        opts = Options()
        if self.headless:
            opts.add_argument("--headless=new")
        opts.add_argument(f"--window-size={self.window_size[0]},{self.window_size[1]}")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)

        # Rotate user agent
        import random
        from scraper.base_scraper import USER_AGENTS
        opts.add_argument(f"user-agent={random.choice(USER_AGENTS)}")

        driver = webdriver.Chrome(options=opts)
        driver.implicitly_wait(self.implicit_wait)
        # Mask webdriver flag
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        log.info("WebDriver started (headless={})".format(self.headless))
        return driver

    # ── Core Methods ──────────────────────────────────────────────────────────

    def get(self, url: str) -> str:
        """Navigate to URL and return page source."""
        log.info(f"Selenium GET → {url}")
        self.driver.get(url)
        return self.driver.page_source

    def wait_for(self, css_selector: str, timeout: int = 15) -> bool:
        """Wait until element matching selector is present."""
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, css_selector))
            )
            return True
        except TimeoutException:
            log.warning(f"Timeout waiting for '{css_selector}'")
            return False

    def scroll_to_bottom(self, pause: float = 1.5, max_scrolls: int = 10) -> None:
        """Scroll down incrementally to trigger lazy-load."""
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        scrolls = 0
        while scrolls < max_scrolls:
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(pause)
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                log.debug("Reached bottom of page.")
                break
            last_height = new_height
            scrolls += 1

    def screenshot(self, path: str = "screenshot.png") -> None:
        if self.driver:
            self.driver.save_screenshot(path)
            log.info(f"Screenshot saved → {path}")

    def soup(self, url: str, wait_for: Optional[str] = None) -> BeautifulSoup:
        """Navigate, optionally wait, return BeautifulSoup."""
        self.get(url)
        if wait_for:
            self.wait_for(wait_for)
        return BeautifulSoup(self.driver.page_source, "lxml")

    # ── Example Scrape ────────────────────────────────────────────────────────

    def scrape_quotes_js(self, url: str = "https://quotes.toscrape.com/js/") -> list[dict]:
        """
        Scrapes the JS-rendered version of quotes.toscrape.com.
        Waits for quotes to be rendered by JavaScript.
        """
        soup = self.soup(url, wait_for="div.quote")
        quotes = []
        for q in soup.select("div.quote"):
            text   = q.select_one("span.text")
            author = q.select_one("small.author")
            tags   = [t.get_text(strip=True) for t in q.select("a.tag")]
            if text and author:
                quotes.append({
                    "text":   text.get_text(strip=True),
                    "author": author.get_text(strip=True),
                    "tags":   ", ".join(tags),
                    "source": "selenium",
                })
        log.info(f"Selenium scraped {len(quotes)} JS quotes")
        return quotes


if __name__ == "__main__":
    with SeleniumScraper(headless=True) as scraper:
        data = scraper.scrape_quotes_js()
        for item in data[:3]:
            print(item)
