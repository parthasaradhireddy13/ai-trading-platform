import asyncio
import json
import os
import time
import httpx
import pandas as pd
from datetime import datetime, timedelta, timezone
from typing import List, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.logger import logger
from app.services.angel_connection import get_angel_client
from app.providers.angel import AngelMarketDataProvider

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])

WATCHLIST_FILE = "watchlist_data.json"
DEFAULT_WATCHLIST = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "SBIN", "BHARTIARTL", "ITC", "LT", "BEL"
]

def load_watchlist() -> List[str]:
    if os.path.exists(WATCHLIST_FILE):
        try:
            with open(WATCHLIST_FILE, "r") as f:
                data = json.load(f)
                return data.get("watchlist", DEFAULT_WATCHLIST)
        except Exception:
            return DEFAULT_WATCHLIST.copy()
    return DEFAULT_WATCHLIST.copy()

def save_watchlist(watchlist: List[str]):
    with open(WATCHLIST_FILE, "w") as f:
        json.dump({"watchlist": watchlist}, f)

ACTIVE_WATCHLIST = load_watchlist()

MASTER_TOKEN_MAP: Dict[str, dict] = {
    "RELIANCE": {"token": "2885", "name": "Reliance Industries"},
    "TCS": {"token": "11536", "name": "Tata Consultancy Services"},
    "HDFCBANK": {"token": "1333", "name": "HDFC Bank"},
    "INFY": {"token": "1594", "name": "Infosys"},
    "ICICIBANK": {"token": "4963", "name": "ICICI Bank"},
    "SBIN": {"token": "3045", "name": "State Bank of India"},
    "BHARTIARTL": {"token": "10604", "name": "Bharti Airtel"},
    "ITC": {"token": "1660", "name": "ITC Limited"},
    "LT": {"token": "11483", "name": "Larsen & Toubro"},
    "BEL": {"token": "383", "name": "Bharat Electronics"},
}

TOKEN_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
_TOKEN_LOCK = asyncio.Lock()
_IS_LOADING = False

# IN-MEMORY CACHE
HINT_CACHE: Dict[str, dict] = {}
CACHE_TTL = 900  # 15 minutes
_BACKGROUND_TASK_RUNNING = False

async def initialize_token_map():
    global _IS_LOADING
    if _IS_LOADING or len(MASTER_TOKEN_MAP) > 100:
        return
        
    async with _TOKEN_LOCK:
        if len(MASTER_TOKEN_MAP) > 100:
            return
            
        _IS_LOADING = True
        try:
            if os.path.exists("angel_tokens_cache.json"):
                with open("angel_tokens_cache.json", "r") as f:
                    cached_data = json.load(f)
                    MASTER_TOKEN_MAP.update(cached_data)
                _IS_LOADING = False
                return

            async with httpx.AsyncClient() as client:
                resp = await client.get(TOKEN_URL, timeout=60.0)
                data = resp.json()
                
                new_tokens = {}
                for item in data:
                    if item.get("exch_seg") == "NSE" and item.get("symbol", "").endswith("-EQ"):
                        clean_sym = item["symbol"].replace("-EQ", "")
                        new_tokens[clean_sym] = {
                            "token": item["token"],
                            "name": item.get("name", clean_sym)
                        }
                MASTER_TOKEN_MAP.update(new_tokens)
                
                try:
                    with open("angel_tokens_cache.json", "w") as f:
                        json.dump(new_tokens, f)
                except Exception:
                    pass
        except Exception as e:
            logger.error(f"Failed to load token list: {e}")
        finally:
            _IS_LOADING = False

class StockQuote(BaseModel):
    symbol: str
    name: str
    price: float
    change_percent: float
    trend: str
    formatted_change: str
    hint: str = "HOLD"

class AddStockRequest(BaseModel):
    symbol: str

async def _warmup_hints_in_background():
    """Silently calculates RSI/MACD for stocks 1-by-1 to prevent rate limits."""
    global _BACKGROUND_TASK_RUNNING
    if _BACKGROUND_TASK_RUNNING:
        return
        
    _BACKGROUND_TASK_RUNNING = True
    provider = AngelMarketDataProvider()
    now = time.time()
    
    try:
        for symbol in ACTIVE_WATCHLIST:
            # Skip if recently cached
            cache_entry = HINT_CACHE.get(symbol)
            if cache_entry and (now - cache_entry["timestamp"] < CACHE_TTL):
                continue
                
            try:
                end = datetime.now(timezone.utc)
                start = end - timedelta(days=60)
                
                data = await provider.get_historical_bars(
                    symbol=symbol, timeframe="1Day", start=start, end=end, exchange="NSE"
                )
                
                if not data or not data.bars or len(data.bars) < 15:
                    HINT_CACHE[symbol] = {"hint": "HOLD", "timestamp": time.time()}
                    continue
                    
                df = pd.DataFrame([b.model_dump() if hasattr(b, 'model_dump') else b for b in data.bars])
                
                delta = df['close'].diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss
                rsi = float((100 - (100 / (1 + rs))).iloc[-1])
                
                exp1 = df['close'].ewm(span=12, adjust=False).mean()
                exp2 = df['close'].ewm(span=26, adjust=False).mean()
                macd_series = exp1 - exp2
                macd = float(macd_series.iloc[-1])
                macd_signal = float(macd_series.ewm(span=9, adjust=False).mean().iloc[-1])

                score = 50
                if rsi < 35: score += 20
                elif 35 <= rsi <= 55: score += 10
                elif rsi > 70: score -= 20
                elif rsi > 60: score -= 5
                if macd > macd_signal: score += 15
                else: score -= 15

                if score >= 60: hint = "BUY"
                elif score <= 35: hint = "SELL"
                else: hint = "HOLD"

                HINT_CACHE[symbol] = {"hint": hint, "timestamp": time.time()}
                
                # STRICT DELAY: 2 full seconds between API calls protects your connection
                await asyncio.sleep(2.0)
                
            except Exception as e:
                logger.warning(f"Background calculation failed for {symbol}: {e}")
                await asyncio.sleep(2.0)
    finally:
        _BACKGROUND_TASK_RUNNING = False

def fetch_angel_quote(client, symbol: str) -> StockQuote:
    """Fetches real-time price instantly using lightweight LTP API."""
    symbol_clean = symbol.upper().replace("-EQ", "")
    meta = MASTER_TOKEN_MAP.get(symbol_clean)
    
    # Read instantly from memory cache instead of requesting API
    cached_hint = HINT_CACHE.get(symbol_clean, {}).get("hint", "HOLD")
    
    if not meta:
        return StockQuote(
            symbol=symbol_clean, name=symbol_clean, price=0.0, 
            change_percent=0.0, trend="neutral", formatted_change="0.00%", hint=cached_hint
        )
    
    try:
        quote = client.ltpData("NSE", f"{symbol_clean}-EQ", meta["token"])
        if quote and quote.get("status") and quote.get("data"):
            ltp = float(quote["data"]["ltp"])
            open_price = float(quote["data"].get("open", ltp))
            
            change = ltp - open_price
            change_pct = (change / open_price * 100) if open_price > 0 else 0.0
            trend = "up" if change_pct > 0 else ("down" if change_pct < 0 else "neutral")

            return StockQuote(
                symbol=symbol_clean, name=meta["name"], price=round(ltp, 2),
                change_percent=round(change_pct, 2), trend=trend,
                formatted_change=f"{'+' if change_pct > 0 else ''}{change_pct:.2f}%",
                hint=cached_hint
            )
    except Exception:
        pass

    return StockQuote(
        symbol=symbol_clean, name=meta["name"], price=0.0,
        change_percent=0.0, trend="neutral", formatted_change="0.00%", hint=cached_hint
    )

@router.get("", response_model=List[StockQuote])
async def get_live_watchlist():
    client = get_angel_client()
    if not client:
        return [
            StockQuote(
                symbol=sym, name=MASTER_TOKEN_MAP.get(sym, {}).get("name", sym), price=0.0,
                change_percent=0.0, trend="neutral", formatted_change="0.00%", hint="HOLD"
            ) for sym in ACTIVE_WATCHLIST
        ]

    # 1. Fire the silent background worker to update hints if they are missing/expired
    asyncio.create_task(_warmup_hints_in_background())

    # 2. Instantly fetch real-time prices for the UI
    results = []
    loop = asyncio.get_running_loop()
    for sym in ACTIVE_WATCHLIST:
        res = await loop.run_in_executor(None, fetch_angel_quote, client, sym)
        if res.price > 0:
            results.append(res)
        await asyncio.sleep(0.05) # Tiny 50ms pause for safety

    hint_priority = {"BUY": 0, "SELL": 1, "HOLD": 2}
    results.sort(key=lambda x: (hint_priority.get(x.hint, 3), -abs(x.change_percent)))
    return results

@router.post("/add")
async def add_to_watchlist(req: AddStockRequest):
    symbol = req.symbol.upper().strip()
    if symbol not in MASTER_TOKEN_MAP:
        raise HTTPException(status_code=400, detail=f"Stock '{symbol}' not found on NSE.")

    if symbol not in ACTIVE_WATCHLIST:
        ACTIVE_WATCHLIST.insert(0, symbol)
        save_watchlist(ACTIVE_WATCHLIST) 
        
    return {"message": f"{symbol} added to watchlist", "watchlist": ACTIVE_WATCHLIST}