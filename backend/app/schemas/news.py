from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

class NewsItem(BaseModel):
    id: str
    headline: str
    summary: str
    url: str
    source: str
    published_at: datetime
    content_available: bool = True

class SentimentResult(BaseModel):
    sentiment: str = Field(description="Must be 'positive', 'negative', or 'neutral'")
    score: float = Field(description="A score between -1.0 (extreme negative) to 1.0 (extreme positive)")
    confidence: float = Field(description="Confidence in the assessment between 0.0 and 1.0")
    summary: str = Field(description="A strictly factual 1-2 sentence summary of the news impact")
    key_events: List[str] = Field(description="List of factual events extracted from the text")
    risk_flags: List[str] = Field(description="Any regulatory or macroeconomic risks mentioned")