"""
scraper/data_processor.py
─────────────────────────────────────────────────────────────────
Data cleaning, transformation, and multi-format export.
Demonstrates:
  • Pandas-based cleaning pipeline
  • Regex extraction
  • Deduplication
  • CSV / JSON / Parquet export
  • NumPy statistics
"""
from __future__ import annotations

import re
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import config
from logger import get_logger

log = get_logger("data_processor")


class DataProcessor:
    """
    Cleans and exports scraped data.

    Usage::

        dp = DataProcessor(records)
        dp.clean()
        dp.export_all("quotes")
        stats = dp.statistics()
    """

    def __init__(self, records: list[dict]):
        self.raw = records
        self.df: pd.DataFrame = pd.DataFrame(records)
        log.info(f"DataProcessor initialised with {len(records)} records, "
                 f"{len(self.df.columns)} columns.")

    # ── Cleaning ──────────────────────────────────────────────────────────────

    def clean(self) -> "DataProcessor":
        """Full cleaning pipeline – chain-able."""
        self._strip_strings()        # strip BEFORE dedup so whitespace variants collapse
        self._drop_duplicates()
        self._remove_unicode_quotes()
        self._coerce_numerics()
        self._fill_missing()
        self._add_metadata()
        log.success(f"Cleaning complete. Rows: {len(self.df)}")
        return self

    def _drop_duplicates(self) -> None:
        before = len(self.df)
        self.df.drop_duplicates(inplace=True)
        dropped = before - len(self.df)
        if dropped:
            log.debug(f"Dropped {dropped} duplicate rows.")

    def _strip_strings(self) -> None:
        str_cols = self.df.select_dtypes(include="object").columns
        for col in str_cols:
            self.df[col] = self.df[col].astype(str).str.strip()

    def _remove_unicode_quotes(self) -> None:
        """Remove curly quotes, zero-width spaces, etc."""
        if "text" in self.df.columns:
            self.df["text"] = (
                self.df["text"]
                .str.replace(r"[\u201c\u201d\u2018\u2019]", '"', regex=True)
                .str.replace(r"\u200b", "", regex=True)
            )

    def _coerce_numerics(self) -> None:
        for col in ["rating", "price_gbp"]:
            if col in self.df.columns:
                self.df[col] = pd.to_numeric(self.df[col], errors="coerce")

    def _fill_missing(self) -> None:
        self.df.fillna("", inplace=True)

    def _add_metadata(self) -> None:
        self.df["scraped_at"] = datetime.utcnow().isoformat()

    # ── Regex Extraction ──────────────────────────────────────────────────────

    def extract_word_count(self) -> "DataProcessor":
        """Add word_count column for text fields."""
        if "text" in self.df.columns:
            self.df["word_count"] = self.df["text"].apply(
                lambda t: len(re.findall(r"\w+", str(t)))
            )
        return self

    def extract_tag_list(self) -> "DataProcessor":
        """Split comma-joined tags into a list (for JSON export)."""
        if "tags" in self.df.columns:
            self.df["tag_list"] = self.df["tags"].apply(
                lambda t: [x.strip() for x in str(t).split(",") if x.strip()]
            )
        return self

    # ── Statistics ────────────────────────────────────────────────────────────

    def statistics(self) -> dict:
        stats: dict = {
            "total_records": len(self.df),
            "columns": list(self.df.columns),
        }
        if "rating" in self.df.columns:
            ratings = self.df["rating"].dropna()
            stats["rating"] = {
                "mean":   round(float(np.mean(ratings)), 2),
                "median": float(np.median(ratings)),
                "std":    round(float(np.std(ratings)), 2),
                "min":    float(ratings.min()),
                "max":    float(ratings.max()),
            }
        if "price_gbp" in self.df.columns:
            prices = self.df["price_gbp"].dropna()
            stats["price_gbp"] = {
                "mean":  round(float(np.mean(prices)), 2),
                "min":   float(prices.min()),
                "max":   float(prices.max()),
                "total": round(float(np.sum(prices)), 2),
            }
        if "word_count" in self.df.columns:
            wc = self.df["word_count"]
            stats["word_count"] = {
                "mean": round(float(wc.mean()), 1),
                "max":  int(wc.max()),
            }
        log.info(f"Statistics: {stats}")
        return stats

    # ── Export ────────────────────────────────────────────────────────────────

    def to_csv(self, name: str) -> Path:
        path = config.CSV_DIR / f"{name}_{_ts()}.csv"
        self.df.to_csv(path, index=False, encoding="utf-8-sig")
        log.success(f"CSV saved → {path}")
        return path

    def to_json(self, name: str) -> Path:
        path = config.JSON_DIR / f"{name}_{_ts()}.json"
        self.df.to_json(path, orient="records", indent=2, force_ascii=False)
        log.success(f"JSON saved → {path}")
        return path

    def to_parquet(self, name: str) -> Path:
        path = config.PARQUET_DIR / f"{name}_{_ts()}.parquet"
        try:
            # Convert list columns to string for parquet compatibility
            df_copy = self.df.copy()
            for col in df_copy.select_dtypes(include="object").columns:
                if df_copy[col].apply(lambda x: isinstance(x, list)).any():
                    df_copy[col] = df_copy[col].astype(str)
            df_copy.to_parquet(path, index=False)
            log.success(f"Parquet saved → {path}")
        except ImportError:
            log.warning("pyarrow not installed – skipping Parquet export. Install with: pip install pyarrow")
        return path

    def export_all(self, name: str) -> dict[str, Path]:
        return {
            "csv":     self.to_csv(name),
            "json":    self.to_json(name),
            "parquet": self.to_parquet(name),
        }


def _ts() -> str:
    return datetime.utcnow().strftime("%Y%m%d_%H%M%S")
