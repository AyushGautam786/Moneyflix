# Angel Stock API Backend (Consolidated)

> A production-ready, fully-consolidated FastAPI backend for Angel Broking stock search and price fetching with duration selection. The entire backend logic is consolidated into a single file, making it extremely easy to plug into any Python project.

---

## Features

- ✅ **Single-File Backend** - Entire codebase (config, service, schemas, routes) is in `app/main.py`.
- ✅ **Seamless Portability** - Simply copy `app/main.py` to any other project to integrate Angel Stock API services.
- ✅ **Dual-Mode Operation** - Runs in **Mock Mode** if credentials/libraries are missing, or **Live API Mode** when credentials and dependencies are available.
- ✅ **Stock Search** - Search stocks by symbol or company name.
- ✅ **Current Price** - Get current stock prices with multiple modes (LTP, QUOTE, FULL) and duration selection (1-365 days).
- ✅ **Historical Data** - Get historical OHLCV data for selected durations.
- ✅ **Market Depth** - View bid/ask levels and order book info.
- ✅ **Stock Comparison** - Compare prices of multiple stocks simultaneously.

---

## Project Structure

```
angel-api-backend/
├── app/
│   └── main.py                # Consolidated single-file backend (FastAPI app, config, service)
├── logs/                      # Application logs
├── .env.example               # Environment variables template
├── requirements.txt           # Python dependencies
├── Procfile                   # Platform-as-a-Service deployment configuration
└── README.md                  # Comprehensive project documentation (This file)
```

---

## Quick Start

### 1. Setup Environment

```bash
# Create virtual environment
python -m venv .venv

# Activate it (Windows)
.venv\Scripts\activate

# Activate it (macOS/Linux)
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment

Copy `.env.example` to `.env` and fill in your credentials to run in Live Mode. If no `.env` is provided, the app will run in **Mock Mode** automatically.

```ini
ANGEL_API_KEY=your_api_key
ANGEL_CLIENT_ID=your_client_id
ANGEL_PASSWORD=your_password
ANGEL_TOTP_SECRET=your_totp_secret
```

### 4. Run the Server

```bash
# Start backend server
python -m uvicorn app.main:app --reload --port 8001
```

Access endpoints at:
- Base URL: `http://localhost:8001`
- Swagger Docs: `http://localhost:8001/docs`

---

## API Endpoints

### Search Endpoints

#### 1. Search Stocks
`GET /api/v1/search/stocks?query=<query>` (or `POST /api/v1/search/stocks` with JSON body `{"query": "<query>"}`)

- **query** (string, required): Stock symbol (e.g. `INFY`) or company name.
- **Response**:
```json
[
  {
    "symbol": "INFY",
    "name": "Infosys Limited",
    "exchange": "NSE",
    "token": "3045",
    "lotsize": 1,
    "instrumenttype": "EQUITY"
  }
]
```

#### 2. Get All Symbols
`GET /api/v1/search/symbols?exchange=NSE`

- **exchange** (string, default: `NSE`): NSE, BSE, NFO, or NCDEX.

---

### Price Endpoints

#### 1. Get Current Price
`GET /api/v1/price/current?token=<token>&mode=<mode>&duration_days=<days>`

- **token** (string, required): Angel token of the stock (e.g., `3045` for INFY).
- **mode** (string, default: `LTP`): `LTP`, `QUOTE`, or `FULL`.
- **duration_days** (int, default: `1`): Historical/context duration (1-365 days).
- **Response**:
```json
{
  "token": "3045",
  "mode": "QUOTE",
  "ltp": 2550.0,
  "close": 2545.5,
  "high": 2560.0,
  "low": 2540.0,
  "open": 2548.0,
  "volume": 2500000,
  "bid": 2549.5,
  "ask": 2550.5,
  "bid_qty": 100,
  "ask_qty": 150,
  "timestamp": "2026-07-09T20:14:00",
  "duration_days": 1
}
```

#### 2. Get Historical Data
`GET /api/v1/price/historical?symbol=<symbol>&exchange=<exchange>&duration=<duration>`

- **symbol** (string, required): Stock symbol.
- **exchange** (string, default: `NSE`): NSE, BSE, NFO, NCDEX.
- **duration** (string, default: `1d`): `1d`, `5d`, `1m`, `3m`, `6m`, `1y`.

#### 3. Get Market Depth
`GET /api/v1/price/market-depth?token=<token>`

#### 4. Compare Stocks
`GET /api/v1/price/compare?tokens=<token1>&tokens=<token2>&duration_days=<days>`

---

## How to Port/Implement in Other Projects

Since the entire backend is encapsulated in `app/main.py`, you can integrate this service into any other project in two ways:

### Method A: Single-File Microservice
Simply copy `app/main.py` directly into your target project. Ensure Pydantic, FastAPI, and requests/smartapi dependencies are in your project's `requirements.txt`.

### Method B: Service Import
If you want to use the `AngelStockService` programmatically in another Python backend without running it as a FastAPI web server:
1. Copy `app/main.py` (you can rename it to `angel_service.py`).
2. Import the service class or initialized service in your other scripts:
   ```python
   from app.main import angel_service

   # Fetch price directly in Python
   price_info = angel_service.get_stock_price(token="3045", mode="LTP")
   print(f"Infosys LTP: {price_info['ltp']}")
   ```

---

## Logging & Troubleshooting

- **Logs**: Date-based rotated logs are automatically created under the `logs/` directory using the `loguru` library.
- **Mock Mode Indicator**: If you see `Angel credentials missing from settings` or `SmartAPI not available` in the console logs, the server is running in mock mode and returning randomized/simulated trading data for NSE stocks. Configure environment variables in `.env` to connect to real-time market data.
