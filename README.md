# Real-Time Stock Sentiment & Price API

> Prototype backend — a Finnhub data proxy built with FastAPI, designed to feed an NLP/ML sentiment-trading pipeline.

---

## Project Structure

```
stock-sentiment-api/
├── app/
│   ├── main.py              # FastAPI app + lifespan (shared HTTP client)
│   ├── config.py            # Pydantic settings (reads from .env)
│   ├── routers/
│   │   ├── search.py        # GET /api/v1/search
│   │   ├── quote.py         # GET /api/v1/quote
│   │   └── news.py          # GET /api/v1/news
│   └── services/
│       └── finnhub.py       # All raw Finnhub HTTP calls
├── .env.example             # Environment variable template
├── requirements.txt
├── Procfile                 # Render / Heroku deployment
└── README.md
```

---

## Quick Start

### 1. Clone & create environment

```bash
# With conda
conda create -n stock-api python=3.11 -y
conda activate stock-api

# Or with venv
python -m venv .venv && source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env and add your Finnhub API key
```

Get a free Finnhub API key at: https://finnhub.io/register

### 4. Run locally

```bash
uvicorn app.main:app --reload
```

Visit **http://localhost:8000/docs** for the interactive Swagger UI.

---

## API Endpoints

### `GET /api/v1/search`

Search for a stock ticker by company name.

| Parameter | Type   | Required | Description              |
|-----------|--------|----------|--------------------------|
| `query`   | string | Yes      | Company name or partial ticker |

**Example:**
```
GET /api/v1/search?query=apple
```

**Response:**
```json
{
  "results": [
    { "description": "APPLE INC", "symbol": "AAPL" }
  ]
}
```

---

### `GET /api/v1/quote`

Real-time price snapshot for a single symbol.

| Parameter | Type   | Required | Description         |
|-----------|--------|----------|---------------------|
| `symbol`  | string | Yes      | Stock ticker (e.g. `AAPL`) |

**Example:**
```
GET /api/v1/quote?symbol=AAPL
```

**Response:**
```json
{
  "symbol": "AAPL",
  "current_price": 189.25,
  "open": 187.50,
  "high": 190.10,
  "low": 186.80,
  "previous_close": 188.00,
  "change": 1.25,
  "change_percent": 0.664
}
```

---

### `GET /api/v1/news`

Recent company news with keyword-based sentiment labels.

| Parameter   | Type   | Required | Description                            |
|-------------|--------|----------|----------------------------------------|
| `symbol`    | string | Yes      | Stock ticker (e.g. `TSLA`)             |
| `from_date` | date   | No       | Start date `YYYY-MM-DD` (default: 7 days ago) |
| `to_date`   | date   | No       | End date `YYYY-MM-DD` (default: today)  |
| `limit`     | int    | No       | Max articles (1–100, default: 20)       |

**Example:**
```
GET /api/v1/news?symbol=TSLA&limit=5
```

**Response:**
```json
{
  "symbol": "TSLA",
  "from_date": "2024-06-19",
  "to_date": "2024-06-26",
  "count": 5,
  "articles": [
    {
      "id": 7321456,
      "datetime": 1719388800,
      "headline": "Tesla beats delivery estimates for Q2",
      "summary": "Tesla reported stronger-than-expected delivery figures...",
      "source": "Reuters",
      "url": "https://...",
      "sentiment": "positive"
    }
  ]
}
```

**Sentiment values:** `positive` | `negative` | `neutral`

> **Note:** The current sentiment tagger is keyword-based (fast heuristic). Replace `_tag_sentiment()` in `app/routers/news.py` with your trained NLP model when ready.

---

## Deployment

### Render

1. Push repo to GitHub.
2. Create a new **Web Service** on [render.com](https://render.com).
3. Set **Build Command:** `pip install -r requirements.txt`
4. Set **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variable: `FINNHUB_API_KEY=<your_key>`

### Heroku

```bash
heroku create
heroku config:set FINNHUB_API_KEY=<your_key>
git push heroku main
```

The `Procfile` is already configured.

---

## Architecture Notes

- **Shared HTTP client** — A single `httpx.AsyncClient` is created at startup and reused across all requests (connection pooling, lower latency).
- **Pydantic response models** — Every endpoint declares an explicit response model; the ML pipeline receives a stable, validated JSON contract.
- **Service layer** — All Finnhub HTTP calls are in `app/services/finnhub.py`. Adding caching (Redis) or rate-limit handling requires changes in one place only.
- **Pluggable sentiment** — `_tag_sentiment()` in `news.py` is isolated so swapping in a transformer model (e.g. FinBERT) is a one-function replacement.

---

## Next Steps (Post-Prototype)

- [ ] Add Redis caching for quotes (TTL ~15s) and news (TTL ~5min)
- [ ] Integrate FinBERT or custom NLP model into the `/news` endpoint
- [ ] Add `/api/v1/signal` endpoint that combines quote + sentiment → trading signal
- [ ] Add API key authentication (FastAPI `HTTPBearer`)
- [ ] Set up rate limiting (e.g. `slowapi`)
- [ ] Add pytest test suite for all three endpoints
