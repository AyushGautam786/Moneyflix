import asyncio
import feedparser
import httpx
from datetime import datetime, timezone
import urllib.parse

async def fetch_domestic_news(ticker: str) -> list[dict]:
    """
    Fetches news from Google News RSS using the ticker symbol.
    """
    articles = []
    
    # Clean the ticker (e.g., 'SBIN-EQ' -> 'SBIN')
    clean_ticker = ticker.split('-')[0].upper()
    
    # Construct a search query
    query = urllib.parse.quote(f'"{clean_ticker}" stock OR "{clean_ticker}" share')
    url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=10.0)
            response.raise_for_status()
            content = response.text
            
        if content:
            feed = feedparser.parse(content)
            for entry in feed.entries:
                headline = entry.get('title', '')
                
                published = entry.get('published_parsed')
                if published:
                    dt = datetime(*published[:6], tzinfo=timezone.utc)
                else:
                    dt = datetime.now(timezone.utc)
                    
                articles.append({
                    "headline": headline,
                    "source": "google_news",
                    "url": entry.get('link', ''),
                    "datetime": int(dt.timestamp())
                })
    except Exception as e:
        print(f"Error fetching Google News for {ticker}: {e}")
        
    return articles
