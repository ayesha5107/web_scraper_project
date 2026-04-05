"""
scheduler/airflow_dag.py
─────────────────────────────────────────────────────────────────
Apache Airflow DAG for production scheduling.
Place this file in your Airflow DAGs folder.

DAG topology:
  start → [scrape_quotes, scrape_books] → process_data → store_db → export_files → end
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator

# ── Default Args ──────────────────────────────────────────────────────────────

default_args = {
    "owner":            "data-engineering",
    "retries":          3,
    "retry_delay":      timedelta(minutes=5),
    "email_on_failure": False,
    "email_on_retry":   False,
}

# ── Task Functions ────────────────────────────────────────────────────────────

def task_scrape_quotes(**ctx) -> None:
    import sys; sys.path.insert(0, "/opt/scraper")
    from scraper.quotes_scraper import QuotesScraper
    records = QuotesScraper(max_pages=5).run()
    ctx["ti"].xcom_push(key="quotes", value=records)


def task_scrape_books(**ctx) -> None:
    import sys; sys.path.insert(0, "/opt/scraper")
    from scraper.books_scraper import BooksScraper
    records = BooksScraper(max_pages=5).run()
    ctx["ti"].xcom_push(key="books", value=records)


def task_process_and_store(**ctx) -> None:
    import sys; sys.path.insert(0, "/opt/scraper")
    from scraper.data_processor import DataProcessor
    from database.db_manager import SQLDatabase

    ti  = ctx["ti"]
    db  = SQLDatabase("postgres")   # use Postgres in production

    quotes = ti.xcom_pull(task_ids="scrape_quotes", key="quotes") or []
    books  = ti.xcom_pull(task_ids="scrape_books",  key="books")  or []

    if quotes:
        dp = DataProcessor(quotes).clean().extract_word_count()
        dp.export_all("quotes")
        db.save_quotes(dp.df.to_dict("records"))

    if books:
        dp = DataProcessor(books).clean()
        dp.export_all("books")
        db.save_books(dp.df.to_dict("records"))


# ── DAG Definition ────────────────────────────────────────────────────────────

with DAG(
    dag_id="web_scraper_pipeline",
    default_args=default_args,
    description="Daily web scraping pipeline",
    schedule_interval="0 6 * * *",   # 06:00 UTC every day
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["scraping", "etl"],
) as dag:

    start = EmptyOperator(task_id="start")
    end   = EmptyOperator(task_id="end")

    scrape_quotes = PythonOperator(
        task_id="scrape_quotes",
        python_callable=task_scrape_quotes,
    )
    scrape_books = PythonOperator(
        task_id="scrape_books",
        python_callable=task_scrape_books,
    )
    process_store = PythonOperator(
        task_id="process_and_store",
        python_callable=task_process_and_store,
    )

    start >> [scrape_quotes, scrape_books] >> process_store >> end
