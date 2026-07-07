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
from datetime import date, timedelta, datetime, timezone
from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from app.services import finnhub
from app.services.scraper import fetch_domestic_news
from app.services.ticker import normalize_symbol

router = APIRouter(tags=["News"])

def _tag_sentiment(request: Request, headline: str) -> str:
    if not headline:
        return "neutral"
    
    try:
        # Request FinBERT pipeline from app state
        finbert = request.app.state.finbert
        if finbert is None:
            from transformers import pipeline, BertTokenizer, BertForSequenceClassification
            model_name = "yiyanghkust/finbert-tone"
            model = BertForSequenceClassification.from_pretrained(model_name, num_labels=3)
            tokenizer = BertTokenizer.from_pretrained(model_name)
            finbert = pipeline("sentiment-analysis", model=model, tokenizer=tokenizer)
            request.app.state.finbert = finbert

        result = finbert(headline)[0]
        # finbert-tone returns 'Positive', 'Negative', 'Neutral'
        return result['label'].lower()
    except Exception as e:
        import traceback
        traceback.print_exc()
        return "neutral"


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

    normalized_symbol = normalize_symbol(symbol)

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

    if not raw_articles:
        raw_articles = [
            {
                "id": idx,
                "datetime": int(datetime.now(timezone.utc).timestamp()),
                "headline": item.get("headline", ""),
                "summary": "",
                "source": item.get("source", "domestic_rss"),
                "url": item.get("url", ""),
            }
            for idx, item in enumerate(fetch_domestic_news(normalized_symbol))
            if item.get("headline")
        ]

    articles = [
        NewsItem(
            id=item.get("id", 0),
            datetime=item.get("datetime", 0),
            headline=item.get("headline", ""),
            summary=item.get("summary", ""),
            source=item.get("source", ""),
            url=item.get("url", ""),
            sentiment=_tag_sentiment(request, item.get("headline", "")),
        )
        for item in raw_articles[:limit]
        if item.get("headline")  # skip empty articles
    ]

    return NewsResponse(
        symbol=normalized_symbol.upper(),
        from_date=str(_from),
        to_date=str(_to),
        count=len(articles),
        articles=articles,
    )
