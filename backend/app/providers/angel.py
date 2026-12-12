import asyncio
import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

load_dotenv()

from app.core.logger import logger
from app.schemas.market import OHLCVBar, MarketDataResponse
from app.providers.base_market import MarketDataProvider
from app.services.angel_connection import get_angel_client

FALLBACK_TOKENS: Dict[str, str] = {
    "RELIANCE": "2885",
    "TCS": "11536",
    "INFY": "1594",
    "HDFCBANK": "1333",
    "TATAMOTORS": "3456",
    "SBIN": "3045",
    "ITC": "1660",
    "BHARTIARTL": "10604",
    "ICICIBANK": "4963",
    "LT": "11483",
    "BEL": "383",
    "HINDUNILVR": "1394",
    "KOTAKBANK": "1922",
    "AXISBANK": "5900",
    "BAJFINANCE": "317",
    "SUNPHARMA": "3351",
    "MARUTI": "10999",
    "TITAN": "3506",
    "HCLTECH": "7229",
    "ADANIENT": "25",
    "ADANIPORTS": "15083",
    "NTPC": "11630",
    "ONGC": "2475",
    "POWERGRID": "14977",
    "ULTRACEMCO": "11532",
    "JSWSTEEL": "11723",
    "TATASTEEL": "3499",
    "WIPRO": "3787",
    "COALINDIA": "20374",
    "BAJAJ-AUTO": "16669",
    "BAJAJFINSV": "16675",
    "M&M": "2031",
    "ASIANPAINT": "236",
    "NESTLEIND": "17963",
    "HINDALCO": "1363",
    "EICHERMOT": "910",
    "GRASIM": "1232",
    "TECHM": "13538",
    "INDIGO": "11195",
    "TRENT": "1964",
    "HAL": "2303",
    "VBL": "18921",
    "DLF": "14732",
    "CIPLA": "694",
    "DRREDDY": "881",
    "APOLLOHOSP": "157",
    "DIVISLAB": "10940",
    "BPCL": "526",
    "IOC": "1624",
    "GAIL": "4717",
}

_FILE_TOKEN_CACHE: Dict[str, str] = {}


def resolve_nse_token(symbol: str) -> str | None:
    clean = symbol.upper().replace("-EQ", "").replace("NSE:", "").replace("BSE:", "").strip()
    if clean in _FILE_TOKEN_CACHE:
        return _FILE_TOKEN_CACHE[clean]

    if os.path.exists("angel_tokens_cache.json"):
        try:
            with open("angel_tokens_cache.json", "r") as f:
                raw = json.load(f)
                for k, v in raw.items():
                    tok = v.get("token") if isinstance(v, dict) else str(v)
                    if tok:
                        _FILE_TOKEN_CACHE[k.upper()] = str(tok)
        except Exception as e:
            logger.warning(f"Failed reading angel_tokens_cache.json: {e}")

    if clean in _FILE_TOKEN_CACHE:
        return _FILE_TOKEN_CACHE[clean]
    return FALLBACK_TOKENS.get(clean)


class AngelMarketDataProvider(MarketDataProvider):
    def __init__(self, client: Optional[Any] = None):
        self._client = client

    async def get_historical_bars(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
        exchange: str = "NSE",
    ) -> MarketDataResponse:
        client = self._client or get_angel_client()
        if not client:
            raise RuntimeError("DATA_UNAVAILABLE: Connect your Angel One SmartAPI keys in Broker Keys first.")

        interval_map = {
            "1Min": "ONE_MINUTE",
            "5Min": "FIVE_MINUTE",
            "15Min": "FIFTEEN_MINUTE",
            "30Min": "THIRTY_MINUTE",
            "1Hour": "ONE_HOUR",
            "1Day": "ONE_DAY",
        }
        interval = interval_map.get(timeframe, "ONE_DAY")

        symbol_token = resolve_nse_token(symbol)
        if not symbol_token:
            raise RuntimeError(f"SYMBOL_NOT_FOUND: No NSE symbol token found for '{symbol}'")

        historicParam = {
            "exchange": exchange,
            "symboltoken": symbol_token,
            "interval": interval,
            "fromdate": start.strftime("%Y-%m-%d %H:%M"),
            "todate": end.strftime("%Y-%m-%d %H:%M"),
        }

        max_retries = 3
        data = []

        for attempt in range(max_retries):
            try:
                response = await asyncio.to_thread(client.getCandleData, historicParam)

                if isinstance(response, str):
                    if "Access denied" in response:
                        raise ValueError("Rate limit exceeded (Access denied)")
                    raise ValueError(f"Invalid string response: {response}")

                if not isinstance(response, dict):
                    raise ValueError(f"Invalid response format: {type(response)}")

                if response.get("status"):
                    data = response.get("data", []) or []
                    break

                error_msg = response.get("message", "Unknown Error")
                raise RuntimeError(f"Angel One API Error: {error_msg}")

            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"Angel One candle fetch retry {attempt + 1} for {symbol}: {e}")
                    await asyncio.sleep(1.5)
                else:
                    logger.error("angel_provider_failed", symbol=symbol, error=str(e))
                    raise RuntimeError(f"DATA_UNAVAILABLE: Failed to retrieve data from Angel One: {str(e)}")

        normalized_bars: List[OHLCVBar] = []
        for b in data:
            o, h, l, c = float(b[1]), float(b[2]), float(b[3]), float(b[4])
            normalized_bars.append(
                OHLCVBar(
                    timestamp=datetime.fromisoformat(str(b[0])),
                    open=o,
                    high=max(h, o, c),
                    low=min(l, o, c),
                    close=c,
                    volume=float(b[5]),
                )
            )

        return MarketDataResponse(
            provider="angel_one",
            exchange=exchange,
            symbol=symbol.upper().replace("-EQ", ""),
            feed="smartapi",
            timeframe=timeframe,
            bars=normalized_bars,
        )