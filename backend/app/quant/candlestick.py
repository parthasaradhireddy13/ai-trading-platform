from typing import List
from app.schemas.market import MarketDataResponse
from app.schemas.quant import PatternResult

def detect_bullish_engulfing(market_data: MarketDataResponse) -> PatternResult:
    if len(market_data.bars) < 2:
        return PatternResult(pattern="bullish_engulfing", detected=False, evidence={})
        
    prev = market_data.bars[-2]
    curr = market_data.bars[-1]
    
    prev_is_bearish = prev.close < prev.open
    curr_is_bullish = curr.close > curr.open
    
    # Strict engulfing rules: current body fully covers previous body
    body_engulfed = (curr.open <= prev.close) and (curr.close >= prev.open)
    
    detected = prev_is_bearish and curr_is_bullish and body_engulfed
    
    return PatternResult(
        pattern="bullish_engulfing",
        detected=bool(detected),
        evidence={
            "prev_bearish": bool(prev_is_bearish),
            "curr_bullish": bool(curr_is_bullish),
            "body_engulfed": bool(body_engulfed)
        }
    )

def detect_doji(market_data: MarketDataResponse) -> PatternResult:
    if len(market_data.bars) < 1:
        return PatternResult(pattern="doji", detected=False, evidence={})
        
    curr = market_data.bars[-1]
    body_size = abs(curr.close - curr.open)
    total_size = curr.high - curr.low
    
    if total_size == 0:
        return PatternResult(pattern="doji", detected=False, evidence={})
        
    # A Doji is defined here as the body being less than 10% of the total candle range
    is_doji = (body_size / total_size) < 0.10
    
    return PatternResult(
        pattern="doji",
        detected=bool(is_doji),
        evidence={"body_to_wick_ratio": round(body_size / total_size, 3)}
    )

def analyze_patterns(market_data: MarketDataResponse) -> List[PatternResult]:
    """Runs all deterministic pattern detectors."""
    return [
        detect_bullish_engulfing(market_data),
        detect_doji(market_data)
    ]