from pydantic import BaseModel
from typing import Any, Dict, List, Optional


class TechnicalIndicators(BaseModel):
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    atr: Optional[float] = None


class PatternResult(BaseModel):
    pattern: str
    detected: bool
    evidence: Dict[str, Any] = {}


class SentimentResult(BaseModel):
    sentiment: str
    score: Optional[float] = None
    confidence: Optional[float] = None
    summary: Optional[str] = None
    key_events: List[str] = []
    risk_flags: List[str] = []


class RiskParameters(BaseModel):
    entry_price: float
    stop_loss: float
    take_profit: float
    position_size: int
    risk_amount: float
    risk_reward_ratio: float
    risk_distance: float