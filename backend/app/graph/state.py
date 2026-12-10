from typing import TypedDict, List, Dict, Any, Optional
from app.schemas.quant import TechnicalIndicators, PatternResult, RiskParameters, SentimentResult

class TradingState(TypedDict, total=False):
    # Base Request Info
    request_id: str
    symbol: str
    exchange: str
    timeframe: str
    account_equity: float
    
    # Raw Data
    market_data: Any
    news: List[Dict[str, Any]]
    
    # Agent Outputs
    indicators: Optional[TechnicalIndicators]
    patterns: List[PatternResult]
    risk: Optional[RiskParameters]
    sentiment: Optional[SentimentResult]
    
    # Final Decisions
    signal: str
    signal_rationale: List[str]
    
    # Proposal Data
    proposal: Optional[Dict[str, Any]]
    proposal_hash: Optional[str]
    
    # Pipeline Metadata
    errors: List[str]
    status: str