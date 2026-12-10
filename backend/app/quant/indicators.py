import pandas as pd
import numpy as np
from app.schemas.quant import TechnicalIndicators


def calculate_indicators(market_data) -> TechnicalIndicators:
    if not market_data or not market_data.bars or len(market_data.bars) < 15:
        return TechnicalIndicators(rsi=None, macd=None, macd_signal=None, atr=None)

    df = pd.DataFrame([b.model_dump() if hasattr(b, "model_dump") else b for b in market_data.bars])

    # RSI (14) with zero-loss protection
    delta = df["close"].diff()
    gain = (delta.where(delta > 0, 0.0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window=14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi"] = df["rsi"].fillna(100.0)

    # MACD (12, 26, 9)
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd"] = exp1 - exp2
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()

    # ATR (14)
    high_low = df["high"] - df["low"]
    high_close = np.abs(df["high"] - df["close"].shift())
    low_close = np.abs(df["low"] - df["close"].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = ranges.max(axis=1)
    df["atr"] = true_range.rolling(14).mean()

    latest = df.iloc[-1]

    return TechnicalIndicators(
        rsi=float(latest["rsi"]) if not pd.isna(latest["rsi"]) else None,
        macd=float(latest["macd"]) if not pd.isna(latest["macd"]) else None,
        macd_signal=float(latest["macd_signal"]) if not pd.isna(latest["macd_signal"]) else None,
        atr=float(latest["atr"]) if not pd.isna(latest["atr"]) else None,
    )