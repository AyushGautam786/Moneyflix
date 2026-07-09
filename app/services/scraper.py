import asyncio
import feedparser
import httpx
from datetime import datetime, timezone

# Common Indian financial RSS feeds
RSS_FEEDS = [
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"
]

async def _fetch_feed(client: httpx.AsyncClient, url: str) -> str:
    try:
        response = await client.get(url, timeout=10.0)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"Error fetching RSS feed {url}: {e}")
        return ""

async def fetch_domestic_news(ticker: str) -> list[dict]:
    """
    Fetches news from domestic RSS feeds and filters for the ticker concurrently.
    This is a basic implementation of a scraping engine via RSS.
    """
    articles = []
    
    async with httpx.AsyncClient() as client:
        tasks = [_fetch_feed(client, url) for url in RSS_FEEDS]
        feed_contents = await asyncio.gather(*tasks)

    for content in feed_contents:
        if not content:
            continue
            
        # feedparser can parse from a string directly
        feed = feedparser.parse(content)
        for entry in feed.entries:
            headline = entry.get('title', '')
            # Very basic keyword matching for the ticker
            if ticker.lower() in headline.lower() or ticker.split('-')[0].lower() in headline.lower():
                # Parse timestamp if available, otherwise use now
                published = entry.get('published_parsed')
                if published:
                    dt = datetime(*published[:6], tzinfo=timezone.utc)
                else:
                    dt = datetime.now(timezone.utc)
                    
                articles.append({
                    "headline": headline,
                    "source": "domestic_rss",
                    "url": entry.get('link', ''),
                    "datetime": int(dt.timestamp())
                })
    return articles
