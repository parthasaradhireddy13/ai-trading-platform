import feedparser
import asyncio
from datetime import datetime, timezone
import time
from typing import List
from urllib.parse import quote

from app.core.logger import logger
from app.schemas.news import NewsItem
from app.providers.base_news import NewsDataProvider

COMPANY_NAME_MAP = {
    "RELIANCE": "Reliance Industries",
    "TCS": "Tata Consultancy Services TCS",
    "INFY": "Infosys",
    "HDFCBANK": "HDFC Bank",
    "TATAMOTORS": "Tata Motors",
    "SBIN": "State Bank of India SBI",
    "ITC": "ITC Limited",
}

class GoogleNewsProvider(NewsDataProvider):
    async def get_company_news(self, symbol: str, start: datetime, end: datetime) -> List[NewsItem]:
        clean_symbol = symbol.upper().replace("-EQ", "").replace("NSE:", "").replace("BSE:", "")
        
        search_term = COMPANY_NAME_MAP.get(clean_symbol, f"{clean_symbol} share")
        search_query = quote(f"{search_term} stock news")
        rss_url = f"https://news.google.com/rss/search?q={search_query}&hl=en-IN&gl=IN&ceid=IN:en"
        
        try:
            # Wrap the blocking feedparser call in asyncio.to_thread
            feed = await asyncio.to_thread(feedparser.parse, rss_url)
            news_items: List[NewsItem] = []
            seen_headlines = set()
            
            for entry in feed.entries:
                headline = entry.title.strip() if hasattr(entry, 'title') else ""
                if not headline or headline in seen_headlines:
                    continue
                seen_headlines.add(headline)
                
                try:
                    pub_time = time.mktime(entry.published_parsed)
                    published_at = datetime.fromtimestamp(pub_time, tz=timezone.utc)
                except Exception:
                    published_at = datetime.now(timezone.utc)
                
                news_items.append(
                    NewsItem(
                        id=entry.id if hasattr(entry, 'id') else entry.link,
                        headline=headline,
                        summary=headline,
                        url=entry.link,
                        source=entry.source.title if hasattr(entry, 'source') and hasattr(entry.source, 'title') else "Google News",
                        published_at=published_at
                    )
                )
            
            return sorted(news_items, key=lambda x: x.published_at, reverse=True)[:10]
            
        except Exception as e:
            logger.error("google_news_provider_failed", error=str(e))
            return []