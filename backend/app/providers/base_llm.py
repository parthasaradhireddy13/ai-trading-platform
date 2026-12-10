from abc import ABC, abstractmethod
from typing import List
from app.schemas.news import NewsItem, SentimentResult

class LLMProvider(ABC):
    """Abstract base class for all LLM interactions."""
    
    @abstractmethod
    async def analyze_sentiment(self, symbol: str, news: List[NewsItem]) -> SentimentResult:
        """Analyze news sentiment and return structured data."""
        pass