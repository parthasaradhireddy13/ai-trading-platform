from abc import ABC, abstractmethod
from datetime import datetime
from typing import List
from app.schemas.news import NewsItem

class NewsDataProvider(ABC):
    """Abstract base class for all news data providers."""
    
    @abstractmethod
    async def get_company_news(self, symbol: str, start: datetime, end: datetime) -> List[NewsItem]:
        """Fetch and deduplicate company news within a timeframe."""
        pass