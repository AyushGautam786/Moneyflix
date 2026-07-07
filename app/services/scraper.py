import feedparser
from datetime import datetime, timezone

# Common Indian financial RSS feeds
RSS_FEEDS = [
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"
]

def fetch_domestic_news(ticker: str) -> list[dict]:
    """
    Fetches news from domestic RSS feeds and filters for the ticker.
    This is a basic implementation of a scraping engine via RSS.
    """
    articles = []
    for feed_url in RSS_FEEDS:
        feed = feedparser.parse(feed_url)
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
