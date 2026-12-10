from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field, model_validator

class OHLCVBar(BaseModel):
    timestamp: datetime
    open: float = Field(..., ge=0)
    high: float = Field(..., ge=0)
    low: float = Field(..., ge=0)
    close: float = Field(..., ge=0)
    volume: float = Field(..., ge=0)

    @model_validator(mode='after')
    def validate_ohlc(self) -> 'OHLCVBar':
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("High must be greater than or equal to Open, Close, and Low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("Low must be less than or equal to Open, Close, and High")
        return self

class MarketDataResponse(BaseModel):
    provider: str
    exchange: str
    symbol: str
    feed: str
    timeframe: str
    bars: List[OHLCVBar]
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    @property
    def is_empty(self) -> bool:
        return len(self.bars) == 0