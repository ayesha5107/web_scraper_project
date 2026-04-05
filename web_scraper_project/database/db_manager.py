"""
database/db_manager.py
─────────────────────────────────────────────────────────────────
Unified database manager supporting SQLite, PostgreSQL, MongoDB.
Demonstrates:
  • SQLAlchemy ORM with two backends
  • MongoDB document storage
  • Batch upsert / insert
  • Schema creation
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import config
from logger import get_logger

log = get_logger("db_manager")


# ── SQLAlchemy Models ─────────────────────────────────────────────────────────

try:
    from sqlalchemy import (
        create_engine, Column, Integer, String, Float, Text,
        DateTime, MetaData, Table, inspect
    )
    from sqlalchemy.orm import DeclarativeBase, Session
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False
    log.warning("SQLAlchemy not installed.")


class SQLDatabase:
    """
    Thin wrapper around SQLAlchemy for SQLite / PostgreSQL.

    Usage::

        db = SQLDatabase("sqlite")        # or "postgres"
        db.save_quotes(records)
        rows = db.fetch_all("quotes")
    """

    BACKENDS = {
        "sqlite":   f"sqlite:///{config.SQLITE_PATH}",
        "postgres": config.POSTGRES_URL,
    }

    def __init__(self, backend: str = "sqlite"):
        if not SQLALCHEMY_AVAILABLE:
            raise RuntimeError("SQLAlchemy not installed. Run: pip install sqlalchemy")
        self.backend = backend
        url = self.BACKENDS.get(backend, self.BACKENDS["sqlite"])
        self.engine = create_engine(url, echo=False)
        self.meta = MetaData()
        self._define_tables()
        self.meta.create_all(self.engine)
        log.info(f"SQLDatabase ready | backend={backend}")

    def _define_tables(self) -> None:
        self.quotes_table = Table(
            "quotes", self.meta,
            Column("id",           Integer, primary_key=True, autoincrement=True),
            Column("text",         Text),
            Column("author",       String(255)),
            Column("tags",         String(512)),
            Column("born_date",    String(100)),
            Column("born_location",String(255)),
            Column("source_url",   String(512)),
            Column("scraped_at",   DateTime, default=datetime.utcnow),
        )
        self.books_table = Table(
            "books", self.meta,
            Column("id",           Integer, primary_key=True, autoincrement=True),
            Column("title",        String(512)),
            Column("rating",       Integer),
            Column("price_gbp",    Float),
            Column("availability", String(100)),
            Column("detail_url",   String(512)),
            Column("source_url",   String(512)),
            Column("scraped_at",   DateTime, default=datetime.utcnow),
        )

    def _batch_insert(self, table: "Table", records: list[dict]) -> int:
        """Insert records, skipping unknown columns."""
        valid_cols = {c.name for c in table.columns}
        clean = [
            {k: v for k, v in r.items() if k in valid_cols}
            for r in records
        ]
        with self.engine.begin() as conn:
            conn.execute(table.insert(), clean)
        log.info(f"Inserted {len(clean)} rows into '{table.name}'")
        return len(clean)

    def save_quotes(self, records: list[dict]) -> int:
        return self._batch_insert(self.quotes_table, records)

    def save_books(self, records: list[dict]) -> int:
        return self._batch_insert(self.books_table, records)

    def fetch_all(self, table_name: str) -> list[dict]:
        table = self.meta.tables.get(table_name)
        if table is None:
            log.error(f"Unknown table: {table_name}")
            return []
        with self.engine.connect() as conn:
            result = conn.execute(table.select())
            rows = [dict(r._mapping) for r in result]
        log.info(f"Fetched {len(rows)} rows from '{table_name}'")
        return rows

    def count(self, table_name: str) -> int:
        from sqlalchemy import text
        with self.engine.connect() as conn:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
            return result.scalar()


# ── MongoDB ───────────────────────────────────────────────────────────────────

try:
    from pymongo import MongoClient, ASCENDING
    PYMONGO_AVAILABLE = True
except ImportError:
    PYMONGO_AVAILABLE = False


class MongoDatabase:
    """
    MongoDB wrapper for unstructured / flexible schemas.

    Usage::

        db = MongoDatabase()
        db.save("quotes", records)
        docs = db.find("quotes", {"author": "Einstein"})
    """

    def __init__(self):
        if not PYMONGO_AVAILABLE:
            raise RuntimeError("pymongo not installed. Run: pip install pymongo")
        self.client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=3000)
        self.db = self.client[config.MONGO_DB]
        log.info(f"MongoDB connected | db={config.MONGO_DB}")

    def save(self, collection: str, records: list[dict]) -> int:
        if not records:
            return 0
        col = self.db[collection]
        clean = [{k: v for k, v in r.items() if k != "_id"} for r in records]
        result = col.insert_many(clean)
        log.info(f"Inserted {len(result.inserted_ids)} docs into '{collection}'")
        return len(result.inserted_ids)

    def find(self, collection: str, query: dict = {}, limit: int = 100) -> list[dict]:
        col = self.db[collection]
        docs = list(col.find(query, {"_id": 0}).limit(limit))
        log.info(f"Found {len(docs)} docs in '{collection}'")
        return docs

    def count(self, collection: str) -> int:
        return self.db[collection].count_documents({})

    def close(self) -> None:
        self.client.close()
        log.info("MongoDB connection closed.")


# ── Factory ───────────────────────────────────────────────────────────────────

def get_database(backend: str = "sqlite"):
    """Factory: returns SQLDatabase or MongoDatabase."""
    if backend == "mongo":
        return MongoDatabase()
    return SQLDatabase(backend)
