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

    normalized_symbol = normalize_symbol(symbol).upper()
    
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

    # Fetch and cache from the external API endpoint in the background
    now = datetime.now(timezone.utc)
    try:
        last_update_doc = await db.news_cache_metadata.find_one({"_id": "last_fetch"})
        should_fetch = True
        if last_update_doc:
            last_fetch = last_update_doc["timestamp"]
            if last_fetch.tzinfo is None:
                last_fetch = last_fetch.replace(tzinfo=timezone.utc)
            # If fetched within the last 10 minutes, skip fetching
            if now - last_fetch < timedelta(minutes=10):
                should_fetch = False
                
        if should_fetch:
            async def background_fetch_and_cache():
                try:
                    print("Background fetching articles from Render news pipeline API...")
                    client = request.app.state.http_client
                    import httpx
                    # Render API endpoint returning all parsed articles
                    resp = await client.get("https://news-pipeline-iqtb.onrender.com/api/articles", timeout=20.0)
                    if resp.status_code == 200:
                        data = resp.json()
                        articles_data = data.get("data", [])
                        
                        if articles_data:
                            from pymongo import UpdateOne
                            operations = []
                            for art in articles_data:
                                published_str = art.get("published_at") or art.get("created_at")
                                dt = None
                                if published_str:
                                    try:
                                        clean_pub = published_str.replace("T", " ").strip()
                                        if "." in clean_pub:
                                            clean_pub = clean_pub.split(".")[0]
                                        dt = datetime.strptime(clean_pub, "%Y-%m-%d %H:%M:%S")
                                        dt = dt.replace(tzinfo=timezone.utc)
                                    except:
                                        dt = datetime.now(timezone.utc)
                                else:
                                    dt = datetime.now(timezone.utc)
                                    
                                doc = {
                                    "_id": art["url_hash"],
                                    "title": art.get("title", ""),
                                    "description": art.get("description", ""),
                                    "content": art.get("content", ""),
                                    "url": art.get("url", ""),
                                    "source": art.get("source", ""),
                                    "published_at": dt,
                                    "sentiment": art.get("sentiment", {}),
                                    "keywords": art.get("keywords", [])
                                }
                                operations.append(
                                    UpdateOne({"_id": doc["_id"]}, {"$set": doc}, upsert=True)
                                )
                            
                            if operations:
                                await db.rendered_articles.bulk_write(operations)
                                
                        # Update last fetch timestamp
                        await db.news_cache_metadata.update_one(
                            {"_id": "last_fetch"},
                            {"$set": {"timestamp": now}},
                            upsert=True
                        )
                        print("Background news cache update complete.")
                except Exception as bg_exc:
                    print(f"Background news fetch/cache failed: {bg_exc}")

            # Check if MongoDB is empty
            total_cached = await db.rendered_articles.count_documents({})
            if total_cached == 0:
                # If database has zero news, block and fetch synchronously so user sees news on first load
                await background_fetch_and_cache()
            else:
                # Stale-While-Revalidate: fetch in background, return current cache instantly
                asyncio.create_task(background_fetch_and_cache())
    except Exception as exc:
        print(f"Failed to trigger cache revalidation: {exc}")

    # Build keywords to search/filter from MongoDB database based on stock name or company name
    clean_symbol = normalized_symbol.split('-')[0].upper()
    keywords = [clean_symbol]
    
    FAMOUS_MAPPINGS = {
        "SBIN": ["State Bank", "SBI"],
        "RELIANCE": ["Reliance"],
        "TCS": ["TCS", "Tata Consultancy"],
        "INFY": ["Infosys"],
        "HDFCBANK": ["HDFC Bank", "HDFC"]
    }
    
    if clean_symbol in FAMOUS_MAPPINGS:
        keywords.extend(FAMOUS_MAPPINGS[clean_symbol])
        
    # Resolve company name from Finnhub to add as keyword
    try:
        search_res = await finnhub.search_symbols(request, clean_symbol)
        for item in search_res.get("result", []):
            sym = item.get("symbol", "").upper()
            if sym.startswith(clean_symbol):
                description = item.get("description", "")
                if description:
                    clean_desc = description.upper()
                    for word in ["INC", "CORP", "LTD", "CO", "PLC", "GROUP", "CLASS A", "CLASS B"]:
                        clean_desc = re.sub(rf"\b{word}\b", "", clean_desc)
                    clean_desc = clean_desc.strip()
                    if clean_desc and clean_desc not in keywords:
                        keywords.append(clean_desc)
                break
    except Exception as e:
        print(f"Error resolving company name for symbol {symbol}: {e}")

    # Filter/search database
    articles = []
    try:
        # Construct regex OR pattern
        regex_pattern = "|".join([re.escape(k) for k in keywords])
        mongo_query = {
            "$or": [
                {"title": {"$regex": regex_pattern, "$options": "i"}},
                {"description": {"$regex": regex_pattern, "$options": "i"}},
                {"keywords": {"$regex": regex_pattern, "$options": "i"}}
            ]
        }
        cursor = db.rendered_articles.find(mongo_query).sort("published_at", -1).limit(limit)
        cached_articles = await cursor.to_list(length=limit)
        
        import hashlib
        for idx, doc in enumerate(cached_articles):
            dt_val = doc.get("published_at")
            if isinstance(dt_val, datetime):
                ts = int(dt_val.timestamp())
            else:
                ts = int(time.time())
                
            polarity = doc.get("sentiment", {}).get("polarity", 0.0)
            if polarity > 0.05:
                sentiment_label = "positive"
            elif polarity < -0.05:
                sentiment_label = "negative"
            else:
                sentiment_label = "neutral"
                
            stable_id = int(hashlib.md5(doc["_id"].encode()).hexdigest(), 16) % (10**8)
            
            articles.append(
                NewsItem(
                    id=stable_id,
                    datetime=ts,
                    headline=doc.get("title", ""),
                    summary=doc.get("description", "") or doc.get("content", ""),
                    source=doc.get("source", ""),
                    url=doc.get("url", ""),
                    sentiment=sentiment_label
                )
            )
    except Exception as exc:
        print(f"Failed to query/parse MongoDB cached news: {exc}")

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
