# Fake Data Generator for Demos

A fast, deterministic, relational synthetic data studio built with **FastAPI**, **SQLAlchemy**, **openpyxl**, and a zero-build modern web UI. Designed specifically for live product walkthroughs, sales dashboards, BI imports, and frontend demos—with **zero PII leakage** and **one-click database reset**.

---

## Key Features

### 1. Data Realism & Localization
- **Contextual accuracy**: Believable names, companies, SKUs, products, departments, job titles, and domain-specific notes—no gibberish strings like `asdf123`.
- **5 Built-in Locales**: `en_IN` (India · `INR ₹` · `+91` · PIN codes), `en_US` (`USD $` · `+1`), `en_GB` (`GBP £` · `+44`), `de_DE` (`EUR €` · `+49`), and `ja_JP` (`JPY ¥` · `+81`).
- **Correlated fields**:
  - `email` derived directly from `first_name` and `last_name`
  - `full_name` composed from `first_name` + `last_name`
  - `state` and `postal_code` matched accurately to `city`
  - `ship_date` always occurs after `order_date` (and is automatically `NULL` when `status == "Cancelled"`)
  - Derived formulas (`line_total = quantity * unit_price`, `tax_usd = percentage_of(amount_usd)`)
- **Business logic & distributions**: Weighted choices (e.g., 70% `Completed`, 20% `Pending`, 10% `Cancelled`), `uniform` / `normal` / `pareto` distributions, and `upward` / `downward` / `seasonal` / `spike` trends visualized with an inline SVG chart.

### 2. Schema & Relational Integrity
- **Custom schema builder**: Add/rename/delete tables and columns with 30 data types, primary keys, unique constraints, `min/max` numeric bounds, string lengths, date windows, and regex patterns (`ORD-2026-[0-9]{5}`).
- **Multi-table referential integrity**: Topological parent-to-child ordering ensures `customers → orders → order_items` and `products` never break during live SQL queries.
- **Controlled edge cases**: Per-column `NULL %` sliders plus an opt-in Edge-Case Injector for `NULL` rows, boundary min/max values, unicode text, long payloads, and zero/negative numbers.
- **Built-in Blueprints**:
  - *E-Commerce Storefront Demo* (`en_IN`)
  - *B2B SaaS Growth Dashboard* (`en_US`)
  - *FinTech Payments & Risk Demo* (`en_GB`)

### 3. Reproducibility & One-Click Reset
- **Deterministic seeding**: Isolated PRNG seeded by `(seed, table_name)` produces the exact same records every time so presenters always know which customer, order, or filter to click.
- **One-click reset**: Wipe mutations performed during a live walkthrough and instantly re-seed the demo database back to its exact initial state.

### 4. Export & Live Integration
- **Multiple export formats**:
  - **CSV** (single table) or **ZIP** (all tables)
  - **JSON** (with metadata + structured records)
  - **SQL INSERT scripts** (`PostgreSQL`, `MySQL`, and `SQLite` dialects, optional `CREATE TABLE` DDL with FK constraints, configurable batch size)
  - **Excel (`.xlsx`)** multi-sheet styled workbook with frozen headers, auto-filters, and a Metadata tab
- **Direct Database Seeding**: Built-in SQLite works out of the box; optional external PostgreSQL or MySQL staging URLs are supported via SQLAlchemy (never hardcoded or persisted).
- **Live Mock REST API**: Full CRUD endpoints at `/api/mock/{table}` with pagination, search, sorting, exact column filters, `?expand=true` child relation expansion, and runtime-adjustable **latency / error-rate simulation**.

### 5. Security, Privacy & Performance
- **Zero PII leakage**: RFC 2606 non-routable email domains (`.example` / `.test`) enabled by default, plus fictional/reserved phone formats.
- **Scalable volume**: Generates **100,000+ rows** in ~1–2 seconds using a pure-Python deterministic engine (includes a one-click benchmark button in the UI).

---

## Project Structure

```text
Fake-Data-Generator-for-Demos/
├── .env.example              # Environment variable placeholders
├── .gitignore                # Excludes .venv, .env, SQLite data, logs, OS files
├── requirements.txt          # Python dependencies
├── run.py                    # Local dev entry point
├── app/
│   ├── config.py             # Environment config via python-dotenv
│   ├── models.py             # Pydantic schemas & validation
│   ├── locales.py            # Zero-PII synthetic locale corpora (5 regions)
│   ├── regex_gen.py          # Lightweight deterministic regex string generator
│   ├── presets.py            # Built-in relational schema presets
│   ├── engine.py             # Deterministic generation engine & analytics
│   ├── exporters.py          # CSV/ZIP, JSON, SQL (PG/MySQL/SQLite), XLSX
│   ├── db.py                 # SQLAlchemy seeding, reset & mock REST CRUD
│   ├── main.py               # FastAPI server & static UI mounting
│   └── static/               # Responsive zero-build Studio UI
│       ├── index.html
│       ├── styles.css
│       └── app.js
└── tests/
    └── test_engine_and_api.py
```

---

## Quick Start

### Prerequisites
- Python **3.10+** (tested on Python 3.12)

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/nihalg007/Fake-Data-Generator-for-Demos.git
cd Fake-Data-Generator-for-Demos

python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables
```bash
cp .env.example .env   # On Windows PowerShell: Copy-Item .env.example .env
```

| Variable | Default | Description |
| :--- | :--- | :--- |
| `HOST` | `127.0.0.1` | Bind address for Uvicorn |
| `PORT` | `8000` | Server port |
| `CORS_ORIGINS` | `http://127.0.0.1:8000,...` | Comma-separated allowed origins |
| `DEFAULT_SEED` | `42` | Default deterministic seed |
| `DEFAULT_LOCALE` | `en_IN` | Default region preset |
| `MAX_ROWS_PER_TABLE` | `250000` | Safety cap per generated table |
| `DEMO_DATABASE_URL` | `sqlite:///./data/demo_store.db` | Built-in demo database URL |
| `EXTERNAL_DATABASE_URL` | *(empty)* | Optional staging PostgreSQL/MySQL SQLAlchemy URL |
| `MOCK_API_KEY` | *(empty)* | Optional `X-API-Key` requirement for `/api/mock/*` |

> **External database drivers**: To seed PostgreSQL or MySQL directly, install the appropriate driver in your environment (`pip install psycopg2-binary` or `pip install pymysql`).

### 4. Run the Studio
```bash
python run.py
```
Open **http://127.0.0.1:8000** in your browser. Interactive OpenAPI docs are available at **http://127.0.0.1:8000/docs**.

---

## Live Mock REST API Examples

The built-in SQLite demo database is auto-seeded on startup with the *E-Commerce Storefront Demo* blueprint.

```bash
# Paginated list with search & sorting
curl "http://127.0.0.1:8000/api/mock/orders?page=1&limit=10&search=Completed&sort=order_total&order=desc"

# Fetch single customer with expanded child orders
curl "http://127.0.0.1:8000/api/mock/customers/<customer_id>?expand=true"

# Create a record live during a demo
curl -X POST "http://127.0.0.1:8000/api/mock/products" \
  -H "Content-Type: application/json" \
  -d '{"product_id": 9999, "sku": "SKU-DMO-9999", "product_name": "Demo Widget", "category": "Electronics", "unit_price": 1299.0, "stock_qty": 10, "in_stock": true}'

# One-click reset back to exact initial deterministic seed
curl -X POST "http://127.0.0.1:8000/api/db/reset"
```

---

## Running Tests

```bash
pytest -v
```

---

## License

MIT License. All generated data is strictly synthetic and intended for demonstrations, testing, and development workflows.
