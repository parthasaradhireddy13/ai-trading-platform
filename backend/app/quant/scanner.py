import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional
import numpy as np
import pandas as pd

from app.core.logger import logger
from app.providers.angel import AngelMarketDataProvider
from app.quant.indicators import calculate_indicators
from app.quant.candlestick import analyze_patterns
from app.quant.signals import evaluate_trading_rules, recommend_execution_product

# Top 100 NSE Large-Cap Universe (Nifty 100) split into Set 1 (Top 50) & Set 2 (Next 50)
NIFTY_100_SET_1: List[str] = [
    "RELIANCE", "HDFCBANK", "BHARTIARTL", "ICICIBANK", "SBIN",
    "TCS", "BAJFINANCE", "LT", "HINDUNILVR", "KOTAKBANK",
    "INFY", "SUNPHARMA", "AXISBANK", "ADANIPORTS", "MARUTI",
    "TITAN", "HCLTECH", "M&M", "ITC", "ADANIPOWER",
    "HAL", "ETERNAL", "ULTRACEMCO", "ADANIENT", "DIVISLAB",
    "JSWSTEEL", "NTPC", "ONGC", "BAJAJ-AUTO", "BAJAJFINSV",
    "BEL", "COALINDIA", "POWERGRID", "NESTLEIND", "ASIANPAINT",
    "HINDZINC", "TATASTEEL", "SHRIRAMFIN", "DMART", "ADANIGREEN",
    "HINDALCO", "EICHERMOT", "GRASIM", "TVSMOTOR", "WIPRO",
    "IOC", "INDIGO", "TECHM", "TORNTPHARM", "SOLARINDS",
]

NIFTY_100_SET_2: List[str] = [
    "TRENT", "VBL", "DLF", "SIEMENS", "PIDILITIND",
    "IRFC", "PFC", "RECLTD", "GAIL", "BPCL",
    "CIPLA", "DRREDDY", "APOLLOHOSP", "MAXHEALTH", "ZYDUSLIFE",
    "TATAPOWER", "TATACONSUM", "TATAMOTORS", "CHOLAFIN", "JIOFIN",
    "BANKBARODA", "PNB", "CANBK", "UNIONBANK", "HDFCLIFE",
    "SBILIFE", "ICICIGI", "HDFCAMC", "MUTHOOTFIN", "BAJAJHLDNG",
    "ABB", "CGPOWER", "POLYCAB", "CUMMINSIND", "HAVELLS",
    "BOSCHLTD", "MOTHERSON", "AMBUJACEM", "SHREECEM", "BRITANNIA",
    "GODREJCP", "DABUR", "MARICO", "COLPAL", "UNITDSPR",
    "INDHOTEL", "LTIM", "PERSISTENT", "MAZDOCK", "LODHA",
]

SCAN_WINDOWS = [7, 15, 30, 40]


def detect_sudden_drift_and_raise(bars: List[Any]) -> Dict[str, Any]:
    """
    Evaluates 7, 15, 30, and 40-day windows for:
    1. Sudden Drift: Abnormal cumulative Z-score drift relative to baseline volatility.
    2. Pick / Raise: Sharp price surge/breakout above prior window range + volume expansion.
    """
    if not bars or len(bars) < 15:
        return {"pattern_detected": False, "pattern_score": 0.0}

    df = pd.DataFrame([b.model_dump() if hasattr(b, "model_dump") else b for b in bars])
    closes = df["close"].astype(float).values
    highs = df["high"].astype(float).values
    lows = df["low"].astype(float).values
    volumes = df["volume"].astype(float).values

    current_close = closes[-1]
    daily_returns = pd.Series(closes).pct_change().dropna()
    daily_vol = float(daily_returns.std()) if len(daily_returns) > 2 else 0.015
    daily_vol = max(daily_vol, 0.005)

    avg_vol_20 = float(np.mean(volumes[-20:])) if len(volumes) >= 20 else float(np.mean(volumes))
    recent_vol_3 = float(np.mean(volumes[-3:])) if len(volumes) >= 3 else avg_vol_20
    volume_surge_ratio = round(recent_vol_3 / avg_vol_20, 2) if avg_vol_20 > 0 else 1.0

    window_stats: Dict[str, Dict[str, Any]] = {}
    best_z = 0.0
    best_window = "7D"
    pick_raise_detected = False
    sudden_drift_detected = False

    # Thresholds scaled by sqrt(window) for statistical drift + pick/raise breakout checks
    window_return_thresholds = {7: 3.5, 15: 5.5, 30: 8.0, 40: 10.0}

    for w in SCAN_WINDOWS:
        if len(closes) <= w:
            continue
        past_close = closes[-(w + 1)]
        ret_pct = ((current_close - past_close) / past_close) * 100.0 if past_close > 0 else 0.0

        # Drift Z-Score = return / (daily_vol * sqrt(w))
        expected_move_pct = (daily_vol * np.sqrt(w)) * 100.0
        z_score = ret_pct / expected_move_pct if expected_move_pct > 0 else 0.0

        # Pick/Raise check: breaking out near/above prior window high with sharp acceleration
        prior_window_high = float(np.max(highs[-(w + 1):-1]))
        prior_window_low = float(np.min(lows[-(w + 1):-1]))
        is_breakout_high = current_close >= prior_window_high * 0.995 and ret_pct >= window_return_thresholds[w]
        is_breakdown_low = current_close <= prior_window_low * 1.005 and ret_pct <= -window_return_thresholds[w]
        is_stat_drift = abs(z_score) >= 1.45 and abs(ret_pct) >= window_return_thresholds[w]

        if is_breakout_high:
            pick_raise_detected = True
        if is_stat_drift or is_breakdown_low:
            sudden_drift_detected = True

        if abs(z_score) > abs(best_z):
            best_z = z_score
            best_window = f"{w}D"

        window_stats[f"{w}d"] = {
            "return_pct": round(ret_pct, 2),
            "z_score": round(float(z_score), 2),
            "breakout": bool(is_breakout_high or is_breakdown_low),
        }

    pattern_detected = bool(pick_raise_detected or sudden_drift_detected)
    drift_direction = "BULLISH" if best_z >= 0 else "BEARISH"

    # Composite pattern score (0 - 100)
    raw_pattern_score = min(100.0, (abs(best_z) * 28.0) + (15.0 if pick_raise_detected else 0.0) + (max(0.0, volume_surge_ratio - 1.0) * 12.0))

    pattern_labels = []
    if pick_raise_detected:
        pattern_labels.append("PICK_RAISE_BREAKOUT")
    if sudden_drift_detected:
        pattern_labels.append("SUDDEN_DRIFT")

    return {
        "pattern_detected": pattern_detected,
        "patterns_matched": pattern_labels,
        "drift_direction": drift_direction,
        "trigger_window": best_window,
        "z_score": round(float(best_z), 2),
        "pattern_score": round(float(raw_pattern_score), 1),
        "volume_surge_ratio": volume_surge_ratio,
        "return_7d_pct": window_stats.get("7d", {}).get("return_pct", 0.0),
        "return_15d_pct": window_stats.get("15d", {}).get("return_pct", 0.0),
        "return_30d_pct": window_stats.get("30d", {}).get("return_pct", 0.0),
        "return_40d_pct": window_stats.get("40d", {}).get("return_pct", 0.0),
        "windows": window_stats,
    }


async def _scan_single_stock(
    provider: AngelMarketDataProvider,
    symbol: str,
    set_number: int,
    trade_mode_filter: str,
    semaphore: asyncio.Semaphore,
) -> Optional[Dict[str, Any]]:
    async with semaphore:
        try:
            end = datetime.now(timezone.utc)
            # Fetch 75 calendar days (~50+ trading days) to cover the 40-trading-day window cleanly
            start = end - timedelta(days=75)

            market_data = await provider.get_historical_bars(
                symbol=symbol,
                timeframe="1Day",
                start=start,
                end=end,
                exchange="NSE",
            )
            if not market_data or market_data.is_empty or len(market_data.bars) < 15:
                return None

            current_price = float(market_data.bars[-1].close)
            indicators = calculate_indicators(market_data)
            candle_patterns = analyze_patterns(market_data)
            drift_info = detect_sudden_drift_and_raise(market_data.bars)

            action, rationale, agent_score = evaluate_trading_rules(
                indicators=indicators,
                patterns=candle_patterns,
                sentiment=None,
                drift_metrics=drift_info,
                trade_mode_filter=trade_mode_filter,
            )

            # Determine direction if pattern triggered even when score is borderline
            effective_direction = action
            if effective_direction == "HOLD" and drift_info["pattern_detected"]:
                if drift_info["drift_direction"] == "BULLISH":
                    effective_direction = "BUY"
                elif trade_mode_filter == "ALL":
                    effective_direction = "SELL"

            rec_product, product_reason = recommend_execution_product(
                direction=effective_direction,
                current_price=current_price,
                atr=indicators.atr,
                drift_metrics=drift_info,
            )

            # Combined ranking score (prioritizes pattern match, falls back to market agent score)
            composite_rank = (
                (drift_info["pattern_score"] * 0.65 + agent_score * 0.35)
                if drift_info["pattern_detected"]
                else float(agent_score)
            )

            return {
                "symbol": symbol,
                "set_number": set_number,
                "current_price": round(current_price, 2),
                "direction": effective_direction,
                "agent_score": agent_score,
                "pattern_matched": drift_info["pattern_detected"],
                "patterns": drift_info["patterns_matched"],
                "trigger_window": drift_info["trigger_window"],
                "z_score": drift_info["z_score"],
                "volume_surge_ratio": drift_info["volume_surge_ratio"],
                "returns": {
                    "7d": drift_info["return_7d_pct"],
                    "15d": drift_info["return_15d_pct"],
                    "30d": drift_info["return_30d_pct"],
                    "40d": drift_info["return_40d_pct"],
                },
                "recommended_product": rec_product,
                "product_reason": product_reason,
                "rationale": rationale[:3],
                "composite_rank": round(composite_rank, 2),
                "source_mode": "PATTERN_MATCH" if drift_info["pattern_detected"] else "MARKET_AGENT_FALLBACK",
            }
        except Exception as e:
            logger.warning(f"Scanner skipped {symbol}: {e}")
            return None


async def run_top100_cascading_scan(
    trade_mode_filter: Literal["ALL", "BUY_ONLY"] = "ALL",
    top_k: int = 5,
) -> Dict[str, Any]:
    """
    1. Scans Set 1 (Top 50 Nifty 100 stocks) across 7, 15, 30, and 40 days for Sudden Drift / Pick-Raise.
    2. If Set 1 does not find enough pattern matches (< top_k), cascades to Set 2 (Next 50 stocks).
    3. Worst-case fallback: If neither Set 1 nor Set 2 matches the drift/pick-raise pattern,
       ranks all scanned stocks using our Multi-Agent Market Scoring engine and returns Top 5.
    """
    provider = AngelMarketDataProvider()
    # Limit concurrency to 4 requests at a time to respect Angel One rate limits
    semaphore = asyncio.Semaphore(4)

    def _filter_by_trade_mode(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if trade_mode_filter == "BUY_ONLY":
            return [x for x in items if x["direction"] == "BUY"]
        return [x for x in items if x["direction"] in ("BUY", "SELL")]

    # --- STEP 1: SCAN SET 1 (TOP 50) ---
    set1_tasks = [
        _scan_single_stock(provider, sym, 1, trade_mode_filter, semaphore)
        for sym in NIFTY_100_SET_1
    ]
    set1_raw = [r for r in await asyncio.gather(*set1_tasks) if r is not None]
    set1_pattern_hits = _filter_by_trade_mode([r for r in set1_raw if r["pattern_matched"]])
    set1_pattern_hits.sort(key=lambda x: x["composite_rank"], reverse=True)

    sets_scanned = [1]
    set2_raw: List[Dict[str, Any]] = []
    set2_pattern_hits: List[Dict[str, Any]] = []

    # --- STEP 2: CASCADE TO SET 2 (NEXT 50) IF SET 1 DID NOT FIND ENOUGH PATTERN MATCHES ---
    if len(set1_pattern_hits) < top_k:
        sets_scanned.append(2)
        set2_tasks = [
            _scan_single_stock(provider, sym, 2, trade_mode_filter, semaphore)
            for sym in NIFTY_100_SET_2
        ]
        set2_raw = [r for r in await asyncio.gather(*set2_tasks) if r is not None]
        set2_pattern_hits = _filter_by_trade_mode([r for r in set2_raw if r["pattern_matched"]])
        set2_pattern_hits.sort(key=lambda x: x["composite_rank"], reverse=True)

    combined_pattern_hits = set1_pattern_hits + set2_pattern_hits
    combined_pattern_hits.sort(key=lambda x: x["composite_rank"], reverse=True)

    # --- STEP 3: WORST-CASE MARKET AGENT FALLBACK ---
    fallback_used = False
    all_scanned = set1_raw + set2_raw

    if len(combined_pattern_hits) >= top_k:
        recommendations = combined_pattern_hits[:top_k]
        scan_outcome = (
            "SET_1_PATTERN_MATCH"
            if len(sets_scanned) == 1
            else "SET_1_AND_SET_2_PATTERN_MATCH"
        )
    else:
        fallback_used = True
        recommendations = list(combined_pattern_hits)
        already_picked = {r["symbol"] for r in recommendations}

        # Fill remaining slots using best market-agent recommendations across scanned stocks
        fallback_pool = [
            r for r in all_scanned
            if r["symbol"] not in already_picked
            and (
                (trade_mode_filter == "BUY_ONLY" and r["direction"] == "BUY")
                or (trade_mode_filter == "ALL" and r["direction"] in ("BUY", "SELL"))
            )
        ]
        fallback_pool.sort(key=lambda x: x["agent_score"], reverse=True)

        # If still fewer than top_k directional calls, include highest-scoring HOLD candidates as market leaders
        if len(recommendations) + len(fallback_pool) < top_k:
            hold_pool = [
                r for r in all_scanned
                if r["symbol"] not in already_picked
                and r["symbol"] not in {f["symbol"] for f in fallback_pool}
            ]
            if trade_mode_filter == "BUY_ONLY":
                hold_pool = [h for h in hold_pool if h["agent_score"] >= 50]
            hold_pool.sort(key=lambda x: x["agent_score"], reverse=True)
            fallback_pool.extend(hold_pool)

        for item in fallback_pool[: max(0, top_k - len(recommendations))]:
            item["source_mode"] = "MARKET_AGENT_FALLBACK"
            recommendations.append(item)

        scan_outcome = "MARKET_AGENT_FALLBACK"

    return {
        "scan_outcome": scan_outcome,
        "sets_scanned": sets_scanned,
        "total_stocks_evaluated": len(all_scanned),
        "pattern_matches_found": len(combined_pattern_hits),
        "fallback_used": fallback_used,
        "trade_mode_filter": trade_mode_filter,
        "windows_analyzed": ["7D", "15D", "30D", "40D"],
        "recommendations": recommendations[:top_k],
    }