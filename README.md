# Equity Backtesting Platform

An end-to-end backtesting platform for fundamental equity strategies on Indian NSE-listed stocks.

**Tech Stack:** Python · FastAPI · PostgreSQL · SQLAlchemy · yfinance · React · Tailwind CSS · Recharts

---

## Architecture

```
backtesting-platform/
├── backend/
│   ├── main.py              # FastAPI app entry point
│   ├── config.py            # Settings (DB URL, CORS)
│   ├── database/
│   │   ├── connection.py    # SQLAlchemy engine + session
│   │   └── models.py        # ORM models: Company, StockPrice, Fundamental, Ratio
│   ├── data/
│   │   ├── stock_list.py    # 120+ NSE tickers with metadata
│   │   ├── fetcher.py       # yfinance OHLCV + fundamentals fetch
│   │   └── loader.py        # Upsert fetched data to PostgreSQL
│   ├── engine/
│   │   ├── filters.py       # Universe filtering (market cap, ROCE, PAT)
│   │   ├── ranking.py       # Single/composite metric ranking
│   │   ├── sizing.py        # Equal / market-cap / metric weighting
│   │   ├── metrics.py       # CAGR, Sharpe, Sortino, Max Drawdown, Calmar
│   │   └── backtest.py      # Core engine + rebalance logic + prebuilt strategies
│   ├── api/
│   │   ├── schemas.py       # Pydantic request/response models
│   │   └── routes.py        # FastAPI route definitions
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── api/client.js    # Axios API calls
    │   └── components/
    │       ├── BacktestForm.jsx       # Full configuration form
    │       ├── ResultsDashboard.jsx   # Orchestrates all result panels
    │       ├── EquityCurve.jsx        # Recharts area chart
    │       ├── DrawdownChart.jsx      # Drawdown chart
    │       ├── MetricsCard.jsx        # CAGR, Sharpe, etc. cards
    │       ├── WinnersLosers.jsx      # Top 10 winners & losers
    │       ├── PortfolioLog.jsx       # Rebalance history + CSV/Excel export
    │       ├── PrebuiltStrategies.jsx # One-click prebuilt strategies
    │       └── DataManager.jsx        # Trigger data ingestion
    └── package.json
```

---

## Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 15+ (running locally or via Docker)

### 1. Database

```bash
# Create database
psql -U postgres -c "CREATE DATABASE backtesting;"
```

Or with Docker:

```bash
docker run -d \
  --name backtesting-db \
  -e POSTGRES_PASSWORD=password \
  -e POSTGRES_DB=backtesting \
  -p 5432:5432 \
  postgres:15
```

### 2. Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your DATABASE_URL if different from default

# Run the server (tables are auto-created on startup)
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

API docs available at: `http://localhost:8000/docs`

### 3. Data Ingestion

After the backend is running, open `http://localhost:8000/docs` and call:

```
POST /api/v1/data/fetch
{ "start_date": "2015-01-01" }
```

Or via the **Data Manager** tab in the frontend. This fetches ~120 stocks and takes 5–15 minutes. Monitor status at `GET /api/v1/data/fetch/status`.

### 4. Frontend

```bash
cd frontend

npm install
npm run dev
```

Frontend runs at: `http://localhost:5173`

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/data/fetch` | Trigger background data ingestion |
| `GET` | `/api/v1/data/fetch/status` | Check ingestion progress |
| `GET` | `/api/v1/stocks` | List all stocks with latest ratios |
| `POST` | `/api/v1/backtest` | Run a custom backtest |
| `GET` | `/api/v1/prebuilt-strategies` | List prebuilt strategies |
| `POST` | `/api/v1/prebuilt-strategies/{id}/run` | Run a prebuilt strategy |
| `GET` | `/api/v1/benchmark` | Nifty 50 price data |
| `GET` | `/api/v1/metrics/supported` | List rankable metrics |
| `GET` | `/api/v1/sectors` | List sectors in DB |

---

## Backtest Engine

### No Look-Ahead Bias
At every rebalance date, only data available on or before that date is used:
- Price data: latest close on/before rebalance date
- Fundamental data: most recent annual report with `fiscal_year_end ≤ rebalance_date`
- Ratios: latest snapshot on/before rebalance date

### Rebalance Frequencies
`monthly` | `quarterly` | `semi-annual` | `yearly`

### Filters
- Market cap range (₹ Crores)
- Min ROCE (%)
- Min ROE (%)
- Require positive PAT (Net Income > 0)

### Ranking
Single or composite (supports averaging multiple metric ranks):
- `roce` — Return on Capital Employed ↓
- `roe` — Return on Equity ↓
- `pe_ratio` — P/E ↑ (lower is better)
- `pb_ratio` — P/B ↑
- `ev_ebitda` — EV/EBITDA ↑
- `market_cap` — Market Cap ↓
- `pat` — Profit After Tax ↓
- `roa` — Return on Assets ↓

### Position Sizing
- `equal` — 1/N per stock
- `market_cap` — proportional to market capitalisation
- `metric` — proportional to any chosen metric (e.g. ROCE)

### Performance Metrics
CAGR · Total Return · Max Drawdown · Sharpe Ratio · Sortino Ratio · Calmar Ratio · Annualised Volatility

---

## Prebuilt Strategies

1. **Quality Momentum** — High ROCE + ROE, quarterly rebalance
2. **Value Screen** — Low P/E + P/B with positive PAT
3. **Large Cap Quality** — Market cap-weighted, top ROE large caps

---

## Data Sources

- **Yahoo Finance** via `yfinance` — OHLCV prices + annual P&L, Balance Sheet, Cash Flow
- **120+ NSE stocks** — Nifty 100 constituents + mid-cap additions
- **Benchmark** — Nifty 50 index (^NSEI)

### Database Schema

| Table | Description |
|-------|-------------|
| `companies` | Company metadata (symbol, name, sector) |
| `stock_prices` | Daily OHLCV + adjusted close |
| `fundamentals` | Annual P&L, Balance Sheet, Cash Flow |
| `ratios` | Point-in-time valuation & performance ratios |

---

## Assumptions

1. **Indian market convention**: fiscal year ends March 31. Fundamental data is applied from the date of the annual report onwards.
2. **No transaction costs or slippage** modelled (can be added as a parameter).
3. **Price used**: adjusted close price to account for corporate actions.
4. **Market cap unit**: INR Crores throughout. yfinance returns absolute INR which is divided by 1 Cr (10M).
5. **ROCE computation**: `EBIT / (Total Assets − Current Liabilities)` from annual fundamentals.

---

## Optional / Bonus Features Implemented

- [x] FastAPI REST endpoints for programmatic backtesting
- [x] Three prebuilt strategies
- [x] Strategy comparison via side-by-side results
- [x] Nifty 50 benchmark data endpoint
- [x] Export results as CSV and Excel (via frontend)
