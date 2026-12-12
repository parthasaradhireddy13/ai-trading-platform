import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from app.core.logger import logger
from app.graph.state import TradingState
from app.providers.angel import AngelMarketDataProvider
from app.providers.gemini import GeminiProvider
from app.providers.google_news import GoogleNewsProvider
from app.quant.candlestick import analyze_patterns
from app.quant.indicators import calculate_indicators
from app.quant.risk import calculate_long_risk, calculate_short_risk
from app.quant.scanner import detect_sudden_drift_and_raise
from app.quant.signals import evaluate_trading_rules, recommend_execution_product
from app.services.angel_connection import get_angel_client_for_profile
from app.api.watchlist import fetch_angel_quote


def _to_native(obj: Any) -> Any:
    """Recursively converts numpy/pandas scalar types to native Python types for msgpack."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if hasattr(obj, "item"):  # numpy.float64, numpy.int64, numpy.bool_, etc.
        return obj.item()
    if isinstance(obj, dict):
        return {str(k): _to_native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_native(v) for v in obj]
    return obj


async def market_data_node(state: TradingState) -> Dict[str, Any]:
    """MarketDataAgent: Fetches 75-day historical bars (covers 7/15/30/40D windows) and syncs live LTP."""
    logger.info("node_start", agent="MarketDataAgent", symbol=state["symbol"])
    client = get_angel_client_for_profile(state.get("user_profile"))
    provider = AngelMarketDataProvider(client=client)
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=75)

    try:
        data = await provider.get_historical_bars(
            symbol=state["symbol"],
            timeframe=state.get("timeframe", "1Day"),
            start=start,
            end=end,
            exchange=state.get("exchange", "NSE"),
        )

        clean_symbol = state["symbol"].upper().replace("-EQ", "").replace("NSE:", "")
        if client and len(data.bars) > 0:
            quote = await asyncio.to_thread(fetch_angel_quote, client, clean_symbol)
            if quote and quote.price > 0:
                latest_bar = data.bars[-1]
                latest_bar.close = float(quote.price)
                latest_bar.high = float(max(latest_bar.high, quote.price))
                latest_bar.low = float(min(latest_bar.low, quote.price))

        return {"market_data": data, "status": "MARKET_DATA_FETCHED"}
    except Exception as e:
        logger.error("market_data_failed", error=str(e))
        return {
            "errors": state.get("errors", []) + [f"MarketDataError: {str(e)}"],
            "status": "FAILED",
        }


async def quant_node(state: TradingState) -> Dict[str, Any]:
    """QuantAgent: Computes RSI, MACD, ATR, and 7/15/30/40-day Sudden Drift / Pick-Raise metrics."""
    if not state.get("market_data") or state["market_data"].is_empty:
        return {"status": "SKIPPED_QUANT"}

    indicators = calculate_indicators(state["market_data"])
    drift_metrics = _to_native(detect_sudden_drift_and_raise(state["market_data"].bars))
    return {
        "indicators": indicators,
        "drift_metrics": drift_metrics,
        "status": "INDICATORS_CALCULATED",
    }


async def pattern_node(state: TradingState) -> Dict[str, Any]:
    """PatternAgent: Detects candlestick chart patterns."""
    if not state.get("market_data") or state["market_data"].is_empty:
        return {"status": "SKIPPED_PATTERNS"}

    patterns = analyze_patterns(state["market_data"])
    return {"patterns": patterns, "status": "PATTERNS_ANALYZED"}


async def news_node(state: TradingState) -> Dict[str, Any]:
    """NewsAgent: Fetches recent company news."""
    provider = GoogleNewsProvider()
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=7)

    news = await provider.get_company_news(symbol=state["symbol"], start=start, end=end)
    return {"news": news, "status": "NEWS_FETCHED"}


async def sentiment_node(state: TradingState) -> Dict[str, Any]:
    """SentimentAgent: Evaluates sentiment score using Gemini."""
    provider = GeminiProvider()
    news = state.get("news", [])
    sentiment = await provider.analyze_sentiment(symbol=state["symbol"], news=news)
    return {"sentiment": sentiment, "status": "SENTIMENT_ANALYZED"}


async def signal_node(state: TradingState) -> Dict[str, Any]:
    """SignalAgent: Runs weighted scoring + Intraday vs Delivery recommendation."""
    indicators = state.get("indicators")
    patterns = state.get("patterns", [])
    sentiment = state.get("sentiment")
    drift_metrics = state.get("drift_metrics")
    market_data = state.get("market_data")
    trade_mode_filter = state.get("trade_mode_filter", "ALL")

    if not indicators:
        return {
            "signal": "HOLD",
            "confidence_score": 50,
            "recommended_product": "DELIVERY",
            "product_reason": "Insufficient indicator data.",
            "signal_rationale": ["Insufficient indicator data to evaluate entry."],
            "status": "SIGNAL_GENERATED",
        }

    action, rationale, score = evaluate_trading_rules(
        indicators=indicators,
        patterns=patterns,
        sentiment=sentiment,
        drift_metrics=drift_metrics,
        trade_mode_filter=trade_mode_filter,
    )

    current_price = float(market_data.bars[-1].close) if market_data and market_data.bars else 0.0
    rec_product, product_reason = recommend_execution_product(
        direction=action,
        current_price=current_price,
        atr=float(indicators.atr) if indicators.atr is not None else None,
        drift_metrics=drift_metrics,
    )

    return {
        "signal": str(action),
        "confidence_score": int(score),
        "recommended_product": str(rec_product),
        "product_reason": str(product_reason),
        "signal_rationale": [str(r) for r in rationale],
        "status": "SIGNAL_GENERATED",
    }


async def risk_node(state: TradingState) -> Dict[str, Any]:
    """RiskAgent: Applies Long/Short target math based on the computed Signal."""
    market_data = state.get("market_data")
    indicators = state.get("indicators")
    signal = state.get("signal", "HOLD")

    if not market_data or not indicators or not indicators.atr or signal == "HOLD":
        return {"risk": None, "status": "RISK_INACTIVE"}

    current_price = float(market_data.bars[-1].close)
    atr = float(indicators.atr)
    account_equity = float(state.get("account_equity", 100000.0))

    try:
        if signal == "BUY":
            risk = calculate_long_risk(account_equity, current_price, atr)
        else:
            risk = calculate_short_risk(account_equity, current_price, atr)

        return {"risk": _to_native(risk.model_dump()), "status": "RISK_CALCULATED"}
    except Exception as e:
        logger.error(f"Risk calculation failed: {e}")
        return {"risk": None, "status": "RISK_FAILED"}


async def proposal_node(state: TradingState) -> Dict[str, Any]:
    """ProposalAgent: Assembles proposal with Intraday/Delivery recommendation and drift analytics."""
    from app.api.settings import app_state

    market_data = state.get("market_data")
    risk = state.get("risk")
    indicators = state.get("indicators")
    sentiment = state.get("sentiment")
    signal = state.get("signal", "HOLD")
    confidence_score = int(state.get("confidence_score", 50))
    drift_metrics = _to_native(state.get("drift_metrics") or {})
    rec_product = state.get("recommended_product", "DELIVERY")
    product_reason = state.get("product_reason", "")

    current_price = float(market_data.bars[-1].close) if market_data and market_data.bars else 0.0

    if signal in ["BUY", "SELL"] and risk:
        risk_payload = _to_native(risk if isinstance(risk, dict) else risk.model_dump())
        entry_price = round(current_price, 2)
        stop_loss = round(float(risk_payload.get("stop_loss", 0.0)), 2)
        take_profit = round(float(risk_payload.get("take_profit", 0.0)), 2)
        position_size = int(risk_payload.get("position_size", 0))

        daily_vol = float(indicators.atr or (current_price * 0.015))
        distance = abs(take_profit - entry_price)
        days = max(1, int(distance / daily_vol)) if daily_vol > 0 else 5

        if rec_product == "INTRADAY" or days <= 1:
            duration_str = "Same Day (Intraday MIS Square-Off)"
        elif days <= 5:
            duration_str = "1 Week (Short Swing Delivery)"
        elif days <= 14:
            duration_str = "2 Weeks (Swing Delivery)"
        elif days <= 30:
            duration_str = "1 Month (Positional Delivery)"
        else:
            duration_str = f"{days // 30} Months (Long Term Delivery)"
    else:
        risk_payload = {
            "entry_price": round(current_price, 2),
            "stop_loss": 0.0,
            "take_profit": 0.0,
            "position_size": 0,
            "risk_amount": 0.0,
            "risk_reward_ratio": 0.0,
        }
        entry_price = round(current_price, 2)
        stop_loss = 0.0
        take_profit = 0.0
        position_size = 0
        duration_str = "N/A - Standby (No Trade Triggered)"

    exec_mode = "PAPER" if app_state.get("paper_trading", True) else "LIVE"

    proposal_data = _to_native({
        "request_id": state["request_id"],
        "symbol": state["symbol"],
        "exchange": state.get("exchange", "NSE"),
        "direction": signal,
        "confidence_score": confidence_score,
        "recommended_product": rec_product,
        "product_reason": product_reason,
        "drift_analysis": drift_metrics,
        "entry_price": entry_price,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "position_size": position_size,
        "estimated_duration": duration_str,
        "market": {
            "current_price": current_price,
            "provider": market_data.provider if market_data else "Angel One",
            "feed": market_data.feed if market_data else "NSE",
        },
        "technical": indicators.model_dump() if indicators else {},
        "risk": risk_payload,
        "sentiment": sentiment.model_dump() if hasattr(sentiment, "model_dump") else sentiment,
        "rationale": state.get("signal_rationale", []),
        "execution_mode": exec_mode,
        "status": "PENDING_HUMAN_APPROVAL",
    })

    canonical_json = json.dumps(proposal_data, sort_keys=True, default=str)
    proposal_hash = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    return {
        "proposal": proposal_data,
        "proposal_hash": proposal_hash,
        "status": "PENDING_HUMAN_APPROVAL",
    }