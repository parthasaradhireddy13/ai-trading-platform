import asyncio
import math
import time
from typing import Any, Dict, List, Literal, Optional

import numpy as np
import pandas as pd
import yfinance as yf
from fastapi import APIRouter, Query
from loguru import logger

router = APIRouter(tags=["scanner"])

# Set 1: Top 50 Nifty Large-Caps
SET_1_SYMBOLS: List[str] = [
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "BHARTIARTL",
    "INFY", "SBIN", "HINDUNILVR", "ITC", "LT",
    "BAJFINANCE", "HCLTECH", "MARUTI", "SUNPHARMA", "AXISBANK",
    "KOTAKBANK", "TITAN", "ULTRACEMCO", "NTPC", "ONGC",
    "TMCV", "ADANIENT", "ADANIPORTS", "POWERGRID", "M&M",
    "ASIANPAINT", "COALINDIA", "BAJAJFINSV", "WIPRO", "NESTLEIND",
    "JSWSTEEL", "TATASTEEL", "GRASIM", "TECHM", "HINDALCO",
    "SBILIFE", "HDFCLIFE", "DRREDDY", "CIPLA", "BRITANNIA",
    "APOLLOHOSP", "DIVISLAB", "EICHERMOT", "INDUSINDBK", "BAJAJ-AUTO",
    "HEROMOTOCO", "TATACONSUM", "BPCL", "ADANIPOWER", "TRENT",
]

# Set 2: Next 50 Nifty Next-50 / Large-Mid Caps
SET_2_SYMBOLS: List[str] = [
    "BEL", "HAL", "VBL", "ETERNAL", "JIOFIN",
    "SIEMENS", "ABB", "DLF", "INDIGO", "CHOLAFIN",
    "BANKBARODA", "PNB", "CANBK", "UNIONBANK", "IOB",
    "GAIL", "IOC", "HINDPETRO", "RECLTD", "PFC",
    "IRFC", "RVNL", "IRCTC", "MAZDOCK", "COCHINSHIP",
    "TVSMOTOR", "MOTHERSON", "BOSCHLTD", "MRF", "ASHOKLEY",
    "PIDILITIND", "HAVELLS", "VOLTAS", "POLYCAB", "CGPOWER",
    "DABUR", "GODREJCP", "MARICO", "COLPAL", "UBL",
    "LUPIN", "AUROPHARMA", "TORNTPHARM", "ALKEM", "ZYDUSLIFE",
    "PERSISTENT", "COFORGE", "MPHASIS", "LTTS", "LTM",
]

_SCANNER_CACHE: Dict[str, Any] = {}
_CACHE_TTL_SECONDS = 300  # 5 minutes during active market hours


def _extract_symbol_df(
    bulk_df: pd.DataFrame, ticker: str, days: int = 75
) -> Optional[pd.DataFrame]:
    """Extracts and cleans a single ticker's OHLCV DataFrame from a batched yf.download result."""
    try:
        if bulk_df is None or bulk_df.empty:
            return None
        if isinstance(bulk_df.columns, pd.MultiIndex):
            if ticker not in bulk_df.columns.get_level_values(0):
                return None
            sub = bulk_df[ticker].copy()
        else:
            sub = bulk_df.copy()

        df = sub.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )[["open", "high", "low", "close", "volume"]].dropna()

        if len(df) >= 42:
            return df.tail(days).reset_index(drop=True)
    except Exception as exc:
        logger.debug(f"Failed parsing {ticker}: {exc}")
    return None


def _batch_fetch_all_candles(
    symbols: List[str], days: int = 75
) -> Dict[str, pd.DataFrame]:
    """
    Downloads OHLCV bars in 2 clean batches of 50 tickers instead of 100 separate
    HTTP sessions, avoiding Yahoo Finance IP rate limits and staying well under 512 MB RAM.
    """
    parsed: Dict[str, pd.DataFrame] = {}
    chunk_size = 50

    for i in range(0, len(symbols), chunk_size):
        chunk = symbols[i : i + chunk_size]
        tickers_str = " ".join(f"{sym}.NS" for sym in chunk)
        try:
            bulk_df = yf.download(
                tickers=tickers_str,
                period="4mo",
                interval="1d",
                group_by="ticker",
                progress=False,
                auto_adjust=False,
                threads=True,
            )
            for sym in chunk:
                df = _extract_symbol_df(bulk_df, f"{sym}.NS", days=days)
                if df is not None:
                    parsed[sym] = df
        except Exception as exc:
            logger.warning(f"Batch download failed for chunk {i // chunk_size + 1}: {exc}")

    # Single-ticker fallback only for any symbols missed in bulk download
    missing = [s for s in symbols if s not in parsed]
    if missing:
        logger.info(f"Retrying {len(missing)} missed symbols individually...")
        for sym in missing[:15]:  # Cap fallback retries to avoid slowdowns
            try:
                hist = yf.Ticker(f"{sym}.NS").history(period="4mo", interval="1d", auto_adjust=False)
                if hist is not None and not hist.empty:
                    df = hist.rename(
                        columns={
                            "Open": "open",
                            "High": "high",
                            "Low": "low",
                            "Close": "close",
                            "Volume": "volume",
                        }
                    )[["open", "high", "low", "close", "volume"]].dropna()
                    if len(df) >= 42:
                        parsed[sym] = df.tail(days).reset_index(drop=True)
            except Exception:
                continue

    return parsed


def _analyze_drift_and_patterns(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Computes 7D, 15D, 30D, and 40D returns, Z-score sudden drift,
    Pick/Raise breakout structure, ATR volatility, and balanced Intraday vs Delivery fit.
    """
    closes = df["close"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    volumes = df["volume"].to_numpy(dtype=float)

    current_price = float(closes[-1])

    def pct_return(lookback: int) -> float:
        idx = max(0, len(closes) - 1 - lookback)
        base = closes[idx]
        if base <= 0:
            return 0.0
        return round(((current_price - base) / base) * 100.0, 2)

    ret_7d = pct_return(7)
    ret_15d = pct_return(15)
    ret_30d = pct_return(30)
    ret_40d = pct_return(40)

    daily_rets = np.diff(closes) / np.maximum(closes[:-1], 1e-6)
    std_daily = float(np.std(daily_rets[-30:])) if len(daily_rets) >= 30 else 0.015
    std_daily = max(std_daily, 0.005)

    window_z = {
        "7d": abs(ret_7d / 100.0) / (std_daily * math.sqrt(7)),
        "15d": abs(ret_15d / 100.0) / (std_daily * math.sqrt(15)),
        "30d": abs(ret_30d / 100.0) / (std_daily * math.sqrt(30)),
        "40d": abs(ret_40d / 100.0) / (std_daily * math.sqrt(40)),
    }
    trigger_window = max(window_z, key=window_z.get)  # type: ignore
    max_z = round(float(window_z[trigger_window]), 2)

    recent_vol = float(np.mean(volumes[-3:])) if len(volumes) >= 3 else 1.0
    base_vol = float(np.mean(volumes[-23:-3])) if len(volumes) >= 23 else max(recent_vol, 1.0)
    vol_ratio = round(recent_vol / max(base_vol, 1.0), 2)

    tr = np.maximum(
        highs[1:] - lows[1:],
        np.maximum(np.abs(highs[1:] - closes[:-1]), np.abs(lows[1:] - closes[:-1])),
    )
    atr_14 = float(np.mean(tr[-14:])) if len(tr) >= 14 else float(np.mean(tr))
    atr_pct = round((atr_14 / max(current_price, 1.0)) * 100.0, 2)

    patterns: List[str] = []
    if max_z >= 1.65:
        patterns.append("SUDDEN_DRIFT")

    prior_high = float(np.max(highs[-35:-5])) if len(highs) >= 35 else float(np.max(highs[:-1]))
    if current_price >= prior_high * 0.985 and ret_30d >= 6.0 and ret_7d > 0:
        patterns.append("PICK_RAISE_BREAKOUT")

    pattern_matched = len(patterns) > 0

    trigger_ret = {"7d": ret_7d, "15d": ret_15d, "30d": ret_30d, "40d": ret_40d}[trigger_window]
    if not pattern_matched:
        direction = "HOLD"
    elif trigger_ret >= 0:
        direction = "BUY"
    else:
        direction = "SELL"

    # Balanced Intraday (MIS) vs Delivery (CNC) logic
    if direction == "SELL":
        recommended_product = "INTRADAY"
        product_reason = (
            "Short-selling on NSE cash equity is permitted only under Intraday (MIS) square-off."
        )
    elif trigger_window == "7d" and (atr_pct >= 3.0 or (abs(ret_7d) >= 6.0 and vol_ratio >= 1.5)):
        recommended_product = "INTRADAY"
        product_reason = (
            f"Sharp 7-day spike ({ret_7d:+.1f}%) with high daily volatility ({atr_pct}% ATR) "
            f"and {vol_ratio}x volume favors same-day Intraday (MIS) momentum capture."
        )
    else:
        recommended_product = "DELIVERY"
        product_reason = (
            f"Sustained {trigger_window.upper()} trend (15D: {ret_15d:+.1f}%, 30D: {ret_30d:+.1f}%, "
            f"40D: {ret_40d:+.1f}%) with {atr_pct}% ATR favors Delivery (CNC) positional hold."
        )

    composite_rank = round((max_z * 25.0) + (vol_ratio * 10.0) + abs(ret_30d) * 0.6, 2)
    agent_score = min(98, max(52, int(55 + max_z * 12 + vol_ratio * 4)))

    return {
        "current_price": round(current_price, 2),
        "direction": direction,
        "agent_score": agent_score,
        "pattern_matched": pattern_matched,
        "patterns": patterns,
        "trigger_window": trigger_window.upper(),
        "z_score": max_z,
        "volume_surge_ratio": vol_ratio,
        "returns": {
            "7d": ret_7d,
            "15d": ret_15d,
            "30d": ret_30d,
            "40d": ret_40d,
        },
        "recommended_product": recommended_product,
        "product_reason": product_reason,
        "rationale": [
            f"Trigger Window: {trigger_window.upper()} (Z-Score {max_z})",
            f"Returns -> 7D: {ret_7d}%, 15D: {ret_15d}%, 30D: {ret_30d}%, 40D: {ret_40d}%",
            f"Volume Surge: {vol_ratio}x | ATR: {atr_pct}%",
        ],
        "composite_rank": composite_rank,
        "source_mode": "BATCHED_PATTERN_MATCH",
    }


@router.get("/scanner/top100")
async def scan_top_100_stocks(
    mode: Literal["ALL", "BUY_ONLY"] = Query("ALL"),
    top_k: int = Query(5, ge=1, le=10),
    scan_both: bool = Query(True),
    force_refresh: bool = Query(False),
):
    now = time.time()
    cached = _SCANNER_CACHE.get("dual_set_raw")

    if not force_refresh and cached and (now - cached["timestamp"] < _CACHE_TTL_SECONDS):
        evaluated_all = cached["data"]
    else:
        target_symbols = SET_1_SYMBOLS + (SET_2_SYMBOLS if scan_both else [])
        set_lookup = {s: 1 for s in SET_1_SYMBOLS}
        set_lookup.update({s: 2 for s in SET_2_SYMBOLS})

        candle_map = await asyncio.to_thread(_batch_fetch_all_candles, target_symbols, 75)

        evaluated_all = []
        for sym in target_symbols:
            df = candle_map.get(sym)
            if df is None or df.empty:
                continue
            metrics = _analyze_drift_and_patterns(df)
            evaluated_all.append(
                {
                    "symbol": sym,
                    "set_number": set_lookup[sym],
                    **metrics,
                }
            )

        if evaluated_all:
            _SCANNER_CACHE["dual_set_raw"] = {"timestamp": now, "data": evaluated_all}

    def filter_set(set_num: int) -> List[Dict[str, Any]]:
        items = [
            r
            for r in evaluated_all
            if r["set_number"] == set_num
            and r["pattern_matched"]
            and r["direction"] != "HOLD"
            and (mode != "BUY_ONLY" or r["direction"] == "BUY")
        ]
        return sorted(items, key=lambda x: x["composite_rank"], reverse=True)[:top_k]

    set_1_top = filter_set(1)
    set_2_top = filter_set(2) if scan_both else []

    return {
        "scan_outcome": "DUAL_SET_COMPLETE",
        "sets_scanned": [1, 2] if scan_both else [1],
        "total_stocks_evaluated": len(evaluated_all),
        "pattern_matches_found": sum(1 for r in evaluated_all if r["pattern_matched"]),
        "fallback_used": False,
        "trade_mode_filter": mode,
        "windows_analyzed": ["7d", "15d", "30d", "40d"],
        "set_1_recommendations": set_1_top,
        "set_2_recommendations": set_2_top,
        "recommendations": (set_1_top + set_2_top)[:top_k],
    }