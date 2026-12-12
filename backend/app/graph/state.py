from typing import TypedDict, List, Dict, Any, Optional
from app.schemas.quant import TechnicalIndicators, PatternResult, RiskParameters, SentimentResult


class TradingState(TypedDict, total=False):
    # Base Request Info
    request_id: str
    symbol: str
    exchange: str
    timeframe: str
    account_equity: float
    trade_mode_filter: str
    user_profile: Optional[Dict[str, Any]]

    # Raw Data
    market_data: Any
    news: List[Dict[str, Any]]

    # Agent Outputs
    indicators: Optional[TechnicalIndicators]
    patterns: List[PatternResult]
    drift_metrics: Dict[str, Any]
    risk: Optional[RiskParameters]
    sentiment: Optional[SentimentResult]

    # Final Decisions
    signal: str
    confidence_score: int
    recommended_product: str
    product_reason: str
    signal_rationale: List[str]

    # Proposal Data
    proposal: Optional[Dict[str, Any]]
    proposal_hash: Optional[str]

    # Pipeline Metadata
    errors: List[str]
    status: str