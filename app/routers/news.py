"""
News Router — /api/v1/news
============================
Fetches company news from Finnhub and attaches a lightweight
sentiment label (positive / negative / neutral) based on headline
keywords — a fast heuristic so the ML model has a baseline signal
before running its own NLP pipeline.
"""

from __future__ import annotations

import re
import time
import asyncio
from datetime import date, timedelta, datetime, timezone
from fastapi import APIRouter, Query, Request
from pydantic import BaseModel
from transformers import pipeline, BertTokenizer, BertForSequenceClassification

from app.services import finnhub
from app.services.scraper import fetch_domestic_news
from app.services.ticker import normalize_symbol

router = APIRouter(tags=["News"])

# Simple in-memory cache for news endpoints
NEWS_CACHE = {}
CACHE_TTL = 600  # 10 minutes in seconds

def _get_from_cache(key: str):
    if key in NEWS_CACHE:
        entry_time, data = NEWS_CACHE[key]
        if time.time() - entry_time < CACHE_TTL:
            return data
    return None

def _set_in_cache(key: str, data):
    NEWS_CACHE[key] = (time.time(), data)

async def _tag_sentiment_batch(request: Request, headlines: list[str]) -> list[str]:
    """Batch processes a list of headlines through the FinBERT model in a background thread."""
    if not headlines:
        return []
    
    try:
        finbert = getattr(request.app.state, "finbert", None)
        if finbert is None:
            def load_model():
                model_name = "yiyanghkust/finbert-tone"
                model = BertForSequenceClassification.from_pretrained(model_name, num_labels=3)
                tokenizer = BertTokenizer.from_pretrained(model_name)
                return pipeline("sentiment-analysis", model=model, tokenizer=tokenizer)
            finbert = await asyncio.to_thread(load_model)
            request.app.state.finbert = finbert

        def run_inference(f, hs):
            # The pipeline handles batching natively when passed a list
            results = f(hs)
            return [res['label'].lower() for res in results]
            
        return await asyncio.to_thread(run_inference, finbert, headlines)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return ["neutral"] * len(headlines)


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class NewsItem(BaseModel):
    id: int
    datetime: int           # Unix timestamp — preserves precision for ML
    headline: str
    summary: str
    source: str
    url: str
    sentiment: str          # "positive" | "negative" | "neutral"


class NewsResponse(BaseModel):
    symbol: str
    from_date: str
    to_date: str
    count: int
    articles: list[NewsItem]


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.get(
    "/news",
    response_model=NewsResponse,
    summary="Get recent company news with sentiment labels",
)
async def news(
    request: Request,
    symbol: str = Query(..., min_length=1, description="Stock ticker, e.g. TSLA"),
    from_date: date = Query(
        default=None,
        description="Start date (YYYY-MM-DD). Defaults to 7 days ago.",
    ),
    to_date: date = Query(
        default=None,
        description="End date (YYYY-MM-DD). Defaults to today.",
    ),
    limit: int = Query(default=20, ge=1, le=100, description="Max articles to return"),
):
    """
    Fetches company news from Finnhub `/company-news` for the given
    date window, attaches a keyword-based sentiment label to each
    headline, and returns a clean, ML-ready payload.
    """
    today = date.today()
    _to   = to_date   or today
    _from = from_date or (today - timedelta(days=7))

    normalized_symbol = normalize_symbol(symbol)
    
    # Check cache first
    cache_key = f"{normalized_symbol}_{_from}_{_to}_{limit}"
    cached_response = _get_from_cache(cache_key)
    if cached_response:
        return cached_response

    # Track ticker in MongoDB for background worker
    try:
        from app.database import get_db
        db = get_db()
        await db.tracked_tickers.update_one(
            {"ticker": symbol.upper()},
            {"$set": {"ticker": symbol.upper()}},
            upsert=True
        )
    except Exception as e:
        print(f"Error tracking ticker {symbol}: {e}")

    raw_articles = []
    try:
        raw_articles = await finnhub.get_company_news(
            request,
            symbol=normalized_symbol,
            from_date=str(_from),
            to_date=str(_to),
        )
    except Exception as exc:
        print(f"Finnhub news fetch failed for {normalized_symbol}: {exc}")

    # Always fetch Google News as well to ensure plenty of coverage
    domestic_news = await fetch_domestic_news(normalized_symbol)
    domestic_articles = [
        {
            "id": idx + 10000, # avoid id collision
            "datetime": item.get("datetime", int(datetime.now(timezone.utc).timestamp())),
            "headline": item.get("headline", ""),
            "summary": "",
            "source": item.get("source", "google_news"),
            "url": item.get("url", ""),
        }
        for idx, item in enumerate(domestic_news)
        if item.get("headline")
    ]
    
    # Combine Finnhub and Google News
    raw_articles.extend(domestic_articles)

    # Filter out empty headlines and limit first
    valid_raw_articles = [item for item in raw_articles if item.get("headline")][:limit]
    
    # Extract headlines for batch sentiment analysis
    headlines = [item.get("headline", "") for item in valid_raw_articles]
    
    # Process sentiments in batch
    sentiments = await _tag_sentiment_batch(request, headlines)

    articles = [
        NewsItem(
            id=item.get("id", 0),
            datetime=item.get("datetime", 0),
            headline=item.get("headline", ""),
            summary=item.get("summary", ""),
            source=item.get("source", ""),
            url=item.get("url", ""),
            sentiment=sentiments[idx] if idx < len(sentiments) else "neutral",
        )
        for idx, item in enumerate(valid_raw_articles)
    ]

    response = NewsResponse(
        symbol=normalized_symbol.upper(),
        from_date=str(_from),
        to_date=str(_to),
        count=len(articles),
        articles=articles,
    )
    
    # Save to cache before returning
    _set_in_cache(cache_key, response)
    
    return response
