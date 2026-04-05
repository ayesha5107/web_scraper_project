"""
tests/test_scraper.py
─────────────────────────────────────────────────────────────────
Pytest test suite covering:
  • BaseScraper (mocked HTTP)
  • DataProcessor cleaning & stats
  • SQLDatabase CRUD
  • FastAPI endpoints
  • Utility functions
"""
from __future__ import annotations

import json
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock, Mock

# ═══════════════════════════════════════════════════════════════
# FIXTURES
# ═══════════════════════════════════════════════════════════════

SAMPLE_QUOTES = [
    {
        "text":   '"The world as we have created it is a process of our thinking."',
        "author": "Albert Einstein",
        "tags":   "change, deep-thoughts",
        "born_date": "March 14, 1879",
        "born_location": "in Ulm, Germany",
        "source_url": "https://quotes.toscrape.com/page/1/",
    },
    {
        "text":   '"It is our choices, Harry, that show what we truly are."',
        "author": "J.K. Rowling",
        "tags":   "choices",
        "born_date": "July 31, 1965",
        "born_location": "in Yate, The United Kingdom",
        "source_url": "https://quotes.toscrape.com/page/1/",
    },
    {
        "text":   '"There are only two ways to live your life."',
        "author": "Albert Einstein",
        "tags":   "inspirational",
        "born_date": "March 14, 1879",
        "born_location": "in Ulm, Germany",
        "source_url": "https://quotes.toscrape.com/page/2/",
    },
]

SAMPLE_BOOKS = [
    {"title": "A Light in the Attic", "rating": 3, "price_gbp": 51.77, "availability": "In stock"},
    {"title": "Tipping the Velvet",   "rating": 1, "price_gbp": 53.74, "availability": "In stock"},
    {"title": "Soumission",           "rating": 1, "price_gbp": 50.10, "availability": "In stock"},
    {"title": "Sharp Objects",        "rating": 4, "price_gbp": 47.82, "availability": "In stock"},
]


@pytest.fixture
def sample_quotes():
    return SAMPLE_QUOTES.copy()


@pytest.fixture
def sample_books():
    return SAMPLE_BOOKS.copy()


@pytest.fixture
def quotes_processor(sample_quotes):
    from scraper.data_processor import DataProcessor
    return DataProcessor(sample_quotes)


@pytest.fixture
def books_processor(sample_books):
    from scraper.data_processor import DataProcessor
    return DataProcessor(sample_books)


@pytest.fixture
def sqlite_db(tmp_path):
    """In-memory / temp SQLite database for tests."""
    import config
    orig = config.SQLITE_PATH
    config.SQLITE_PATH = str(tmp_path / "test.db")
    from database.db_manager import SQLDatabase
    db = SQLDatabase("sqlite")
    yield db
    config.SQLITE_PATH = orig


# ═══════════════════════════════════════════════════════════════
# BASE SCRAPER TESTS
# ═══════════════════════════════════════════════════════════════

class TestBaseScraper:

    def test_random_headers_returns_dict(self):
        from scraper.base_scraper import BaseScraper
        s = BaseScraper()
        headers = s._random_headers()
        assert isinstance(headers, dict)
        assert "User-Agent" in headers

    def test_user_agent_rotates(self):
        from scraper.base_scraper import BaseScraper, USER_AGENTS
        s = BaseScraper()
        agents = {s._random_headers()["User-Agent"] for _ in range(30)}
        assert len(agents) > 1, "User-Agent should rotate"

    def test_absolute_url_joins_correctly(self):
        from scraper.base_scraper import BaseScraper
        s = BaseScraper()
        result = s.absolute_url("https://example.com/page/", "../author/einstein")
        assert result.startswith("https://")

    def test_no_proxy_by_default(self):
        from scraper.base_scraper import BaseScraper
        s = BaseScraper(use_proxy=False)
        assert not s.session.proxies

    @patch("scraper.base_scraper.requests.Session.get")
    def test_get_calls_requests(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = b"hello"
        mock_resp.text = "<html></html>"
        mock_resp.raise_for_status = lambda: None
        mock_get.return_value = mock_resp

        from scraper.base_scraper import BaseScraper
        s = BaseScraper()
        resp = s.get("https://example.com")
        assert mock_get.called

    def test_parse_not_implemented(self):
        from scraper.base_scraper import BaseScraper
        s = BaseScraper()
        with pytest.raises(NotImplementedError):
            s.parse(None, "")

    def test_run_not_implemented(self):
        from scraper.base_scraper import BaseScraper
        s = BaseScraper()
        with pytest.raises(NotImplementedError):
            s.run()


# ═══════════════════════════════════════════════════════════════
# DATA PROCESSOR TESTS
# ═══════════════════════════════════════════════════════════════

class TestDataProcessor:

    def test_initialises_dataframe(self, quotes_processor):
        assert isinstance(quotes_processor.df, pd.DataFrame)
        assert len(quotes_processor.df) == len(SAMPLE_QUOTES)

    def test_clean_adds_scraped_at(self, quotes_processor):
        quotes_processor.clean()
        assert "scraped_at" in quotes_processor.df.columns

    def test_clean_drops_duplicates(self):
        from scraper.data_processor import DataProcessor
        dupes = SAMPLE_QUOTES + [SAMPLE_QUOTES[0]]   # one exact duplicate
        dp = DataProcessor(dupes)
        dp.clean()
        assert len(dp.df) == len(SAMPLE_QUOTES)

    def test_strip_strings(self, quotes_processor):
        quotes_processor.df.loc[0, "author"] = "  Einstein  "
        quotes_processor._strip_strings()
        assert quotes_processor.df.loc[0, "author"] == "Einstein"

    def test_extract_word_count(self, quotes_processor):
        quotes_processor.clean().extract_word_count()
        assert "word_count" in quotes_processor.df.columns
        assert quotes_processor.df["word_count"].min() > 0

    def test_extract_tag_list(self, quotes_processor):
        quotes_processor.clean().extract_tag_list()
        assert "tag_list" in quotes_processor.df.columns
        assert isinstance(quotes_processor.df["tag_list"].iloc[0], list)

    def test_statistics_returns_total(self, quotes_processor):
        quotes_processor.clean()
        stats = quotes_processor.statistics()
        assert stats["total_records"] == len(SAMPLE_QUOTES)

    def test_statistics_numeric_rating(self, books_processor):
        books_processor.clean()
        stats = books_processor.statistics()
        assert "rating" in stats
        assert 1 <= stats["rating"]["mean"] <= 5

    def test_to_csv_creates_file(self, quotes_processor, tmp_path):
        import config
        config.CSV_DIR = tmp_path
        quotes_processor.clean()
        path = quotes_processor.to_csv("test_quotes")
        assert path.exists()
        df = pd.read_csv(path)
        assert len(df) == len(SAMPLE_QUOTES)

    def test_to_json_creates_file(self, quotes_processor, tmp_path):
        import config
        config.JSON_DIR = tmp_path
        quotes_processor.clean()
        path = quotes_processor.to_json("test_quotes")
        assert path.exists()
        with open(path) as f:
            data = json.load(f)
        assert isinstance(data, list)

    def test_to_parquet_creates_file(self, quotes_processor, tmp_path):
        import config
        config.PARQUET_DIR = tmp_path
        quotes_processor.clean()
        path = quotes_processor.to_parquet("test_quotes")
        assert path.exists()
        df = pd.read_parquet(path)
        assert len(df) > 0

    def test_fill_missing_no_nan(self, sample_quotes):
        from scraper.data_processor import DataProcessor
        sample_quotes[0]["tags"] = None
        dp = DataProcessor(sample_quotes)
        dp.clean()
        assert dp.df["tags"].isna().sum() == 0


# ═══════════════════════════════════════════════════════════════
# DATABASE TESTS
# ═══════════════════════════════════════════════════════════════

class TestSQLDatabase:

    def test_tables_created(self, sqlite_db):
        from sqlalchemy import inspect
        inspector = inspect(sqlite_db.engine)
        tables = inspector.get_table_names()
        assert "quotes" in tables
        assert "books" in tables

    def test_save_and_fetch_quotes(self, sqlite_db, sample_quotes):
        sqlite_db.save_quotes(sample_quotes)
        rows = sqlite_db.fetch_all("quotes")
        assert len(rows) == len(sample_quotes)

    def test_save_and_fetch_books(self, sqlite_db, sample_books):
        sqlite_db.save_books(sample_books)
        rows = sqlite_db.fetch_all("books")
        assert len(rows) == len(sample_books)

    def test_count_returns_int(self, sqlite_db, sample_quotes):
        sqlite_db.save_quotes(sample_quotes)
        count = sqlite_db.count("quotes")
        assert isinstance(count, int)
        assert count == len(sample_quotes)

    def test_save_empty_list_ok(self, sqlite_db):
        result = sqlite_db.save_quotes([])
        assert result == 0

    def test_unknown_table_fetch_returns_empty(self, sqlite_db):
        rows = sqlite_db.fetch_all("nonexistent_table")
        assert rows == []


# ═══════════════════════════════════════════════════════════════
# FASTAPI TESTS
# ═══════════════════════════════════════════════════════════════

class TestFastAPI:

    @pytest.fixture
    def client(self, sqlite_db):
        # Patch the db used by the API
        from api import main as api_module
        api_module.db = sqlite_db
        from fastapi.testclient import TestClient
        return TestClient(api_module.app)

    def test_root_returns_200(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "running" in resp.json()["message"].lower()

    def test_status_endpoint(self, client):
        resp = client.get("/status")
        assert resp.status_code == 200
        body = resp.json()
        assert "quotes_count" in body
        assert "books_count" in body

    def test_get_quotes_empty(self, client):
        resp = client.get("/quotes")
        assert resp.status_code == 200
        assert "data" in resp.json()

    def test_get_books_empty(self, client):
        resp = client.get("/books")
        assert resp.status_code == 200
        assert "data" in resp.json()

    def test_quote_not_found(self, client):
        resp = client.get("/quotes/9999")
        assert resp.status_code == 404

    def test_delete_quotes(self, client):
        resp = client.delete("/data/quotes")
        assert resp.status_code == 200

    def test_delete_invalid_table(self, client):
        resp = client.delete("/data/invalid_table")
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════
# UTILITY / REGEX TESTS
# ═══════════════════════════════════════════════════════════════

class TestUtils:

    def test_price_regex(self):
        from scraper.books_scraper import BooksScraper
        s = BooksScraper.__new__(BooksScraper)
        assert s._clean_price("£51.77") == 51.77
        assert s._clean_price("Â£10.00") == 10.00
        assert s._clean_price("N/A") == 0.0

    def test_rating_map_complete(self):
        from scraper.books_scraper import RATING_MAP
        for word in ["One", "Two", "Three", "Four", "Five"]:
            assert word in RATING_MAP
        assert RATING_MAP["Five"] == 5
