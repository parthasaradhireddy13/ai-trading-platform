import httpx
from datetime import datetime
from typing import List

from app.core.config import settings
from app.core.logger import logger
from app.schemas.news import NewsItem
from app.providers.base_news import NewsDataProvider

class FinnhubNewsProvider(NewsDataProvider):
    def __init__(self):
        self.base_url = "https://finnhub.io/api/v1"
        self.api_key = settings.finnhub_api_key.get_secret_value()

    async def get_company_news(self, symbol: str, start: datetime, end: datetime) -> List[NewsItem]:
        url = f"{self.base_url}/company-news"
        params = {
            "symbol": symbol,
            "from": start.strftime("%Y-%m-%d"),
            "to": end.strftime("%Y-%m-%d"),
            "token": self.api_key
        }

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                
                news_items: List[NewsItem] = []
                seen_headlines = set()
                
                for item in data:
                    # Deduplication: Finnhub sometimes returns the same story from multiple sources
                    headline = item.get("headline", "").strip()
                    if headline in seen_headlines or not headline:
                        continue
                    seen_headlines.add(headline)
                    
                    news_items.append(
                        NewsItem(
                            id=str(item.get("id", "")),
                            headline=headline,
                            summary=item.get("summary", ""),
                            url=item.get("url", ""),
                            source=item.get("source", ""),
                            published_at=datetime.fromtimestamp(item.get("datetime", 0))
                        )
                    )
                
                # Sort newest first and limit to top 15 to save LLM context window
                return sorted(news_items, key=lambda x: x.published_at, reverse=True)[:15]
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    logger.warning("finnhub_rate_limit_exceeded")
                else:
                    logger.error("finnhub_api_error", status_code=e.response.status_code)
                return [] # Return empty list so the workflow continues safely without news
            except Exception as e:
                logger.error("finnhub_provider_failed", error=str(e))
                return []