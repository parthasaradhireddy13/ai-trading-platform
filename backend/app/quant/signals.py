from typing import Tuple, List, Optional, Dict, Any
from app.schemas.quant import TechnicalIndicators, PatternResult, SentimentResult


def recommend_execution_product(
    direction: str,
    current_price: float,
    atr: Optional[float],
    drift_metrics: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str]:
    """
    Decides whether INTRADAY (MIS) or DELIVERY (CNC) is better for the trade.
    Returns (product_type, explanation).
    """
    if direction == "HOLD":
        return "DELIVERY", "Standby mode: no active entry triggered."

    # On Indian NSE cash segment, short-selling (SELL without existing holdings) requires INTRADAY (MIS)
    if direction == "SELL":
        return (
            "INTRADAY",
            "Short-selling on NSE cash equity is permitted only under Intraday (MIS) square-off."
        )

    atr_pct = ((atr / current_price) * 100.0) if (atr and current_price > 0) else 1.5
    drift_7d = (drift_metrics or {}).get("return_7d_pct", 0.0)
    drift_15d = (drift_metrics or {}).get("return_15d_pct", 0.0)
    drift_30d = (drift_metrics or {}).get("return_30d_pct", 0.0)
    drift_40d = (drift_metrics or {}).get("return_40d_pct", 0.0)
    volume_surge = (drift_metrics or {}).get("volume_surge_ratio", 1.0)

    # High intraday volatility + sudden short-term spike -> Intraday capture
    if atr_pct >= 2.2 and (abs(drift_7d) >= 4.0 or volume_surge >= 1.8):
        return (
            "INTRADAY",
            f"High daily volatility ({atr_pct:.2f}% ATR) with sharp 7-day spike ({drift_7d:+.1f}%) and {volume_surge:.1f}x volume favors same-day Intraday (MIS) momentum capture."
        )

    # Sustained multi-window trend across 15d/30d/40d -> Delivery swing/positional hold
    if drift_30d > 3.0 or drift_40d > 4.0 or (drift_15d > 2.5 and atr_pct < 2.2):
        return (
            "DELIVERY",
            f"Sustained multi-window trend (15D: {drift_15d:+.1f}%, 30D: {drift_30d:+.1f}%, 40D: {drift_40d:+.1f}%) with controlled volatility ({atr_pct:.2f}% ATR) favors Delivery (CNC) positional hold."
        )

    if atr_pct >= 1.8:
        return (
            "INTRADAY",
            f"Elevated intraday range ({atr_pct:.2f}% ATR) suits Intraday (MIS) risk control."
        )

    return (
        "DELIVERY",
        f"Steady trend structure ({atr_pct:.2f}% ATR) supports Delivery (CNC) holding without forced EOD square-off."
    )


def evaluate_trading_rules(
    indicators: TechnicalIndicators,
    patterns: List[PatternResult],
    sentiment: Optional[SentimentResult] = None,
    drift_metrics: Optional[Dict[str, Any]] = None,
    trade_mode_filter: str = "ALL",
) -> Tuple[str, List[str], int]:
    """
    Evaluates multi-factor signals using a weighted scoring model (0 to 100).
    Returns (action, rationale, clamped_score).
    """
    rationale: List[str] = []
    score = 50

    # 1. RSI Scoring
    rsi = indicators.rsi
    if rsi is not None:
        if rsi < 35:
            score += 20
            rationale.append(f"RSI is oversold at {rsi:.1f} (Bullish rebound potential)")
        elif 35 <= rsi <= 55:
            score += 10
            rationale.append(f"RSI is in healthy upward momentum at {rsi:.1f}")
        elif rsi > 70:
            score -= 20
            rationale.append(f"RSI is overbought at {rsi:.1f} (Exhaustion risk)")
        elif rsi > 60:
            score -= 5
            rationale.append(f"RSI is running hot at {rsi:.1f}")

    # 2. MACD Momentum
    if indicators.macd is not None and indicators.macd_signal is not None:
        macd_diff = indicators.macd - indicators.macd_signal
        if macd_diff > 0:
            score += 15
            rationale.append(f"MACD line is above signal line (+{macd_diff:.2f}) - Bullish trend")
        else:
            score -= 15
            rationale.append(f"MACD line is below signal line ({macd_diff:.2f}) - Bearish pressure")

    # 3. Candlestick Patterns
    detected_bullish = [p.pattern for p in patterns if p.detected and "bullish" in p.pattern.lower()]
    detected_bearish = [p.pattern for p in patterns if p.detected and "bearish" in p.pattern.lower()]

    if detected_bullish:
        score += 15
        rationale.append(f"Bullish candlestick pattern: {', '.join(detected_bullish)}")
    elif detected_bearish:
        score -= 15
        rationale.append(f"Bearish candlestick pattern: {', '.join(detected_bearish)}")
    else:
        rationale.append("No dominant candlestick reversal pattern detected")

    # 4. Multi-Window Sudden Drift / Pick-Raise Boost
    if drift_metrics and drift_metrics.get("pattern_detected"):
        drift_dir = drift_metrics.get("drift_direction", "BULLISH")
        trigger_win = drift_metrics.get("trigger_window", "7D")
        if drift_dir == "BULLISH":
            score += 12
            rationale.append(f"Sudden upward drift/pick-raise detected across {trigger_win} window (+{drift_metrics.get('max_move_pct', 0):.1f}%)")
        else:
            score -= 12
            rationale.append(f"Sudden downward drift/drop detected across {trigger_win} window ({drift_metrics.get('min_move_pct', 0):.1f}%)")

    # 5. News Sentiment
    if sentiment and getattr(sentiment, "score", None) is not None:
        if sentiment.score > 0.2:
            score += 10
            rationale.append(f"News sentiment is favorable (Score: {sentiment.score:+.2f})")
        elif sentiment.score < -0.2:
            score -= 10
            rationale.append(f"News sentiment is negative (Score: {sentiment.score:+.2f})")
        else:
            rationale.append("News sentiment is neutral or quiet")
    else:
        rationale.append("News sentiment unavailable (API limit reached or no recent news)")

    score = max(0, min(100, score))

    if score >= 60:
        action = "BUY"
        rationale.insert(0, f"Strong confluence detected (Confidence Score: {score}/100)")
    elif score <= 35:
        if trade_mode_filter == "BUY_ONLY":
            action = "HOLD"
            rationale.insert(0, f"Bearish structure detected (Score: {score}/100), suppressed due to BUY-ONLY mode.")
        else:
            action = "SELL"
            rationale.insert(0, f"Bearish distribution detected (Weakness Score: {score}/100)")
    else:
        action = "HOLD"
        rationale.insert(0, f"Indecisive market structure (Score: {score}/100). Capital protection prioritized.")

    return action, rationale, score