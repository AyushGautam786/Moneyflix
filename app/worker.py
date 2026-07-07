import asyncio
from datetime import datetime, timezone, date, timedelta
from app.database import get_db
from app.services.finnhub import get_company_news
from app.services.scraper import fetch_domestic_news
import hashlib

_worker_task = None
_is_running = False

def calculate_polarity(label: str) -> float:
    if label == "positive":
        return 1.0
    elif label == "negative":
        return -1.0
    return 0.0

async def aggregation_loop(app):
    global _is_running
    _is_running = True
    
    while _is_running:
        try:
            print("Running scheduled sentiment aggregation worker...")
            db = get_db()
            
            # Get all tracked tickers
            tracked = await db.tracked_tickers.find().to_list(length=100)
            tickers = [t['ticker'] for t in tracked]
            
            # Default fallback if empty
            if not tickers:
                tickers = ["RELIANCE-EQ", "SBIN-EQ"]
                
            today = date.today()
            _from = str(today - timedelta(days=1))
            _to = str(today)

            for ticker in tickers:
                # 1. Fetch Finnhub News
                # Create a dummy request object to pass to finnhub function
                class DummyRequest:
                    pass
                req = DummyRequest()
                req.app = app
                
                finnhub_news = await get_company_news(req, ticker, _from, _to)
                finnhub_docs = []
                for item in finnhub_news:
                    if item.get("headline"):
                        finnhub_docs.append({
                            "headline": item["headline"],
                            "source": "finnhub",
                            "datetime": item.get("datetime", int(datetime.now(timezone.utc).timestamp()))
                        })
                        
                # 2. Fetch Domestic News
                domestic_news = fetch_domestic_news(ticker)
                
                # Combine
                all_news = finnhub_docs + domestic_news
                
                for item in all_news:
                    headline = item["headline"]
                    headline_hash = hashlib.md5(headline.encode('utf-8')).hexdigest()
                    
                    # Deduplicate in DB
                    exists = await db.news_sentiment_store.find_one({"_id": headline_hash})
                    if not exists:
                        # Calculate Sentiment
                        finbert = app.state.finbert
                        sentiment_label = "neutral"
                        confidence_score = 0.5
                        if finbert is not None:
                            try:
                                result = finbert(headline)[0]
                                sentiment_label = result['label'].lower()
                                confidence_score = result.get('score', 0.8) # Approximation if not returned directly
                            except:
                                pass
                        
                        polarity = calculate_polarity(sentiment_label)
                        
                        # Store
                        doc = {
                            "_id": headline_hash,
                            "ticker": ticker.upper(),
                            "timestamp": datetime.fromtimestamp(item["datetime"], timezone.utc),
                            "source": item["source"],
                            "headline": headline,
                            "sentiment_label": sentiment_label,
                            "confidence_score": confidence_score,
                            "polarity_score": polarity
                        }
                        await db.news_sentiment_store.insert_one(doc)
            
            print(f"Aggregation complete for {len(tickers)} tickers.")
        except Exception as e:
            print(f"Error in aggregation worker: {e}")
            
        # Wait 15 minutes (900 seconds)
        await asyncio.sleep(900)

def start_worker(app):
    global _worker_task
    _worker_task = asyncio.create_task(aggregation_loop(app))

def stop_worker():
    global _is_running, _worker_task
    _is_running = False
    if _worker_task:
        _worker_task.cancel()
