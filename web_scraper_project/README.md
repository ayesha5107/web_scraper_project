# 🕷️ Web Scraper Project

> **Production-grade web scraping system** — built with Python, FastAPI, Streamlit, Docker, and more.  
> Resume-ready full-stack project covering every layer of the data engineering pipeline.

---

## 📁 Project Structure

```
web_scraper_project/
├── scraper/
│   ├── base_scraper.py       # Base HTTP scraper (retry, UA rotation, proxy)
│   ├── quotes_scraper.py     # Concrete scraper – quotes.toscrape.com
│   ├── books_scraper.py      # Concrete scraper – books.toscrape.com
│   ├── async_scraper.py      # Async aiohttp scraper
│   ├── selenium_scraper.py   # Selenium for JS-rendered pages
│   └── data_processor.py     # Pandas cleaning + CSV/JSON/Parquet export
├── database/
│   └── db_manager.py         # SQLite / PostgreSQL / MongoDB layer
├── api/
│   └── main.py               # FastAPI REST API with CRUD endpoints
├── dashboard/
│   └── app.py                # Streamlit interactive dashboard
├── scheduler/
│   ├── scheduler.py          # Lightweight `schedule`-based cron jobs
│   └── airflow_dag.py        # Apache Airflow DAG definition
├── tests/
│   └── test_scraper.py       # Pytest suite (50+ tests)
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml    # API + Dashboard + Postgres + Mongo
├── .github/
│   └── workflows/ci-cd.yml   # GitHub Actions: lint → test → build → deploy
├── main.py                   # Unified CLI entry point
├── config.py                 # Centralised settings from .env
├── logger.py                 # Loguru structured logging
├── requirements.txt
└── .env.example
```

---

## 🚀 Quick Start

### 1. Clone & install

```bash
git clone https://github.com/yourname/web-scraper-project.git
cd web-scraper-project

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # edit as needed
```

### 2. Scrape data

```bash
# Scrape quotes (3 pages)
python main.py scrape quotes --pages 3

# Scrape books (5 pages, min 4-star rating)
python main.py scrape books --pages 5 --min-rating 4

# Run full pipeline (quotes + books)
python main.py full --pages 5
```

### 3. Launch the API

```bash
python main.py api
# → http://localhost:8000
# → http://localhost:8000/docs  (Swagger UI)
```

### 4. Launch the Dashboard

```bash
python main.py dashboard
# → http://localhost:8501
```

### 5. Run tests

```bash
python main.py test
# or directly:
pytest tests/ -v
```

---

## 🐳 Docker

```bash
cd docker
docker-compose up --build
```

| Service      | URL                   |
|--------------|-----------------------|
| FastAPI      | http://localhost:8000 |
| Swagger Docs | http://localhost:8000/docs |
| Dashboard    | http://localhost:8501 |
| PostgreSQL   | localhost:5432        |
| MongoDB      | localhost:27017       |

---

## 🌐 API Endpoints

| Method | Endpoint         | Description                        |
|--------|------------------|------------------------------------|
| GET    | `/`              | Health check                       |
| GET    | `/status`        | DB record counts                   |
| GET    | `/quotes`        | List quotes (filter: author, tag)  |
| GET    | `/quotes/{id}`   | Single quote                       |
| GET    | `/books`         | List books (filter: rating, price) |
| POST   | `/scrape`        | Trigger background scrape job      |
| DELETE | `/data/{table}`  | Clear a table                      |

---

## ⚙️ Configuration

All settings are read from `.env` (see `.env.example`):

| Variable              | Default           | Description                  |
|-----------------------|-------------------|------------------------------|
| `POSTGRES_HOST`       | `localhost`       | PostgreSQL host              |
| `SQLITE_PATH`         | `data/scraper.db` | SQLite file path             |
| `MONGO_URI`           | `mongodb://...`   | MongoDB connection string    |
| `SCRAPERAPI_KEY`      | –                 | ScraperAPI proxy key         |
| `REQUEST_DELAY_MIN`   | `1`               | Min delay between requests   |
| `MAX_RETRIES`         | `3`               | HTTP retry attempts          |
| `CONCURRENT_REQUESTS` | `5`               | Async concurrency limit      |

---

## 🔒 Anti-Bot Techniques

- **Rotating User-Agents** — random selection from real browser UAs per request
- **Random delays** — configurable min/max sleep between requests
- **Proxy support** — ScraperAPI and BrightData integration
- **Headless Chrome stealth** — disables `navigator.webdriver` flag
- **Tenacity retry** — exponential back-off on connection errors

---

## 🗄️ Database Backends

```python
from database.db_manager import get_database

db = get_database("sqlite")    # Development
db = get_database("postgres")  # Production
db = get_database("mongo")     # Unstructured data
```

---

## ⏰ Scheduling

### Lightweight (development)
```bash
python main.py schedule
# Quotes every 6h, Books every 12h, Health check every 30m
```

### Apache Airflow (production)
Copy `scheduler/airflow_dag.py` to your Airflow DAGs folder.  
The DAG runs daily at 06:00 UTC with parallel quote + book scraping.

---

## 🧪 Testing

```
tests/
└── test_scraper.py
    ├── TestBaseScraper   (7 tests)  – mocked HTTP, UA rotation
    ├── TestDataProcessor (12 tests) – cleaning, export, stats
    ├── TestSQLDatabase   (6 tests)  – CRUD, schema
    ├── TestFastAPI       (7 tests)  – endpoints via TestClient
    └── TestUtils         (3 tests)  – regex, rating map
```

```bash
pytest tests/ -v --tb=short
```

---

## 📊 Tech Stack (Resume)

| Layer          | Technologies                                      |
|----------------|---------------------------------------------------|
| Language       | Python 3.11, OOP, async/await                     |
| Scraping       | BeautifulSoup, Requests, Selenium, aiohttp        |
| Anti-bot       | Tenacity, Rotating UAs, Proxy integration         |
| Data           | Pandas, NumPy, Regex, CSV/JSON/Parquet            |
| Database       | SQLAlchemy, PostgreSQL, MongoDB, SQLite            |
| API            | FastAPI, Pydantic, Uvicorn                        |
| Dashboard      | Streamlit, Plotly, Matplotlib                     |
| Scheduling     | schedule, Apache Airflow                          |
| DevOps         | Docker, docker-compose, GitHub Actions, Render    |
| Testing        | Pytest, pytest-asyncio, unittest.mock             |
| Code Quality   | Black, Flake8, Loguru                             |

---

## 📜 License

MIT © 2024
