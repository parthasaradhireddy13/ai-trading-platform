import asyncio
import time
from typing import Any, Dict, List, Optional
import os
import requests
import numpy as np
import yfinance as yf
from fastapi import APIRouter, HTTPException
from loguru import logger
from app.services.angel_connection import get_angel_client

router = APIRouter(prefix="/api/v1/portfolio", tags=["Portfolio"])

_ALERT_COOLDOWN: Dict[str, float] = {}
_ALERT_TTL_SECONDS = 1800  # Avoid repeating identical Telegram alerts within 30 mins


def send_telegram_alert(message: str, dedupe_key: Optional[str] = None) -> bool:
    """Sends instant push notifications via Telegram Bot API if configured in Render."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return False

    now = time.time()
    if dedupe_key:
        last_sent = _ALERT_COOLDOWN.get(dedupe_key, 0.0)
        if now - last_sent < _ALERT_TTL_SECONDS:
            return False
        _ALERT_COOLDOWN[dedupe_key] = now

    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        resp = requests.post(
            url,
            json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
            timeout=8,
        )
        return resp.status_code == 200
    except Exception as exc:
        logger.warning(f"Telegram alert failed: {exc}")
        return False


def _evaluate_holding_action(
    symbol: str, entry_price: float, current_price: float, pnl_pct: float, is_intraday: bool
) -> Dict[str, Any]:
    """
    Analyzes short-term momentum, EMA support, and drawdown risk to tell the user
    whether to WAIT (rising momentum) or SELL IMMEDIATELY (protect profit / cut loss).
    """
    max_loss_limit = -2.0 if is_intraday else -5.0
    action = "WAIT"
    urgency = "NORMAL"
    reason = "Trend intact. Hold and trail stop-loss."
    stop_loss = round(entry_price * (0.98 if is_intraday else 0.95), 2)
    take_profit = round(entry_price * (1.04 if is_intraday else 1.10), 2)

    try:
        hist = yf.Ticker(f"{symbol}.NS").history(period="1mo", interval="1d", auto_adjust=False)
        if hist is not None and len(hist) >= 10:
            closes = hist["Close"].to_numpy(dtype=float)
            highs = hist["High"].to_numpy(dtype=float)
            lows = hist["Low"].to_numpy(dtype=float)

            live_px = current_price if current_price > 0 else float(closes[-1])
            ema_5 = float(np.mean(closes[-5:]))
            ema_10 = float(np.mean(closes[-10:]))
            recent_3d_ret = ((live_px - closes[-4]) / max(closes[-4], 1e-6)) * 100.0

            tr = np.maximum(
                highs[1:] - lows[1:],
                np.maximum(np.abs(highs[1:] - closes[:-1]), np.abs(lows[1:] - closes[:-1])),
            )
            atr = float(np.mean(tr[-10:])) if len(tr) >= 10 else live_px * 0.02
            trailing_sl = round(max(entry_price * (1 + max_loss_limit / 100.0), live_px - 1.5 * atr), 2)
            stop_loss = trailing_sl
            take_profit = round(max(live_px + 2.0 * atr, entry_price * 1.05), 2)

            if pnl_pct <= max_loss_limit:
                action = "SELL IMMEDIATELY"
                urgency = "CRITICAL"
                reason = f"Loss threshold breached ({pnl_pct:+.2f}%). Exit now to prevent deeper loss."
            elif live_px < ema_5 and live_px < ema_10 and recent_3d_ret < -1.8:
                action = "SELL IMMEDIATELY"
                urgency = "HIGH"
                reason = f"Price broke below 5D & 10D support (3D momentum {recent_3d_ret:+.1f}%). Downside risk active."
            elif pnl_pct >= 6.0 and live_px < ema_5:
                action = "SELL IMMEDIATELY"
                urgency = "HIGH"
                reason = f"Profit protection ({pnl_pct:+.1f}%): Momentum fading below 5D average — lock in gains."
            elif live_px >= ema_5 and recent_3d_ret > 0.5:
                action = "WAIT (RISING)"
                urgency = "GOOD"
                reason = f"Bullish momentum (+{recent_3d_ret:.1f}% 3D) above 5D support (₹{ema_5:.1f}). Hold for ₹{take_profit:.1f}."
            else:
                action = "HOLD / WATCH"
                urgency = "NORMAL"
                reason = f"Consolidating near ₹{live_px:.1f}. Keep strict stop-loss at ₹{stop_loss:.1f}."
    except Exception as exc:
        logger.debug(f"Technical guard fallback for {symbol}: {exc}")
        if pnl_pct <= max_loss_limit:
            action = "SELL IMMEDIATELY"
            urgency = "CRITICAL"
            reason = f"Drawdown hit {pnl_pct:+.2f}%. Exit to protect capital."

    return {
        "ai_action": action,
        "urgency": urgency,
        "ai_reason": reason,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
    }


def _collect_angel_portfolio() -> Dict[str, Any]:
    """Pulls live Open Positions, Demat Holdings, and Past Trade History from Angel One."""
    client = get_angel_client()
    if not client:
        raise HTTPException(status_code=500, detail="Angel One connection failed. Check API keys / TOTP.")

    unified_items: List[Dict[str, Any]] = []
    seen_symbols = set()

    # 1. Fetch Today's Open Positions (Intraday / Carryforward)
    try:
        pos_resp = client.position()
        for p in (pos_resp.get("data") or []):
            net_qty = int(p.get("netqty", 0))
            if net_qty == 0:
                continue
            sym = p.get("tradingsymbol", "").replace("-EQ", "").upper()
            entry_px = float(p.get("averageprice", 0.0))
            ltp = float(p.get("ltp", entry_px))
            pnl = float(p.get("pnl", (ltp - entry_px) * net_qty))
            pnl_pct = ((ltp - entry_px) / entry_px * 100.0) if entry_px > 0 else 0.0
            product = p.get("producttype", "INTRADAY")

            guard = _evaluate_holding_action(sym, entry_px, ltp, pnl_pct, is_intraday=(product == "INTRADAY"))
            unified_items.append({
                "id": f"POS_{sym}",
                "symbol": sym,
                "source": f"POSITION ({product})",
                "direction": "BUY" if net_qty > 0 else "SELL",
                "position_size": abs(net_qty),
                "entry_price": round(entry_px, 2),
                "current_price": round(ltp, 2),
                "unrealized_pnl": round(pnl, 2),
                "pnl_percent": round(pnl_pct, 2),
                **guard,
            })
            seen_symbols.add(sym)
    except Exception as exc:
        logger.warning(f"Angel One position() fetch warning: {exc}")

    # 2. Fetch Delivery Demat Holdings
    try:
        hold_resp = client.holding()
        for h in (hold_resp.get("data") or []):
            qty = int(h.get("quantity", 0))
            if qty <= 0:
                continue
            sym = h.get("tradingsymbol", "").replace("-EQ", "").upper()
            if sym in seen_symbols:
                continue
            entry_px = float(h.get("averageprice", 0.0))
            ltp = float(h.get("ltp", entry_px))
            pnl = float(h.get("profitandloss", (ltp - entry_px) * qty))
            pnl_pct = float(h.get("pnlpercentage", ((ltp - entry_px) / entry_px * 100.0) if entry_px > 0 else 0.0))

            guard = _evaluate_holding_action(sym, entry_px, ltp, pnl_pct, is_intraday=False)
            unified_items.append({
                "id": f"HOLD_{sym}",
                "symbol": sym,
                "source": "DELIVERY HOLDING",
                "direction": "BUY",
                "position_size": qty,
                "entry_price": round(entry_px, 2),
                "current_price": round(ltp, 2),
                "unrealized_pnl": round(pnl, 2),
                "pnl_percent": round(pnl_pct, 2),
                **guard,
            })
    except Exception as exc:
        logger.warning(f"Angel One holding() fetch warning: {exc}")

    # 3. Fetch Past Trade / Order History
    history: List[Dict[str, Any]] = []
    try:
        ord_resp = client.orderBook()
        for o in (ord_resp.get("data") or [])[:25]:
            history.append({
                "id": o.get("orderid"),
                "symbol": o.get("tradingsymbol", "").replace("-EQ", "").upper(),
                "qty": int(o.get("quantity", 0)),
                "side": o.get("transactiontype", "").upper(),
                "type": o.get("ordertype", "").upper(),
                "status": o.get("status", "").upper(),
                "filled_price": float(o.get("averageprice", 0.0)),
                "submitted_at": o.get("orderupdatetime", "N/A"),
            })
    except Exception as exc:
        logger.warning(f"Angel One orderBook() fetch warning: {exc}")

    return {"positions": unified_items, "history": history}


@router.get("/overview")
async def get_portfolio_overview():
    """Returns combined Angel One holdings, live positions, AI Hold/Sell signals, and trade history."""
    return await asyncio.to_thread(_collect_angel_portfolio)


@router.get("/positions")
async def get_live_positions():
    data = await asyncio.to_thread(_collect_angel_portfolio)
    return data["positions"]


@router.get("/history")
async def get_order_history():
    data = await asyncio.to_thread(_collect_angel_portfolio)
    return data["history"]


@router.post("/positions/{symbol}/close")
def manual_close_position(symbol: str):
    """Squares off an open position OR sells a delivery holding on Angel One."""
    client = get_angel_client()
    if not client:
        raise HTTPException(status_code=500, detail="Angel One connection failed.")

    clean_symbol = symbol.upper().replace("POS_", "").replace("HOLD_", "").replace("-EQ", "")

    try:
        # Check open intraday/F&O positions first
        pos_resp = client.position()
        for p in (pos_resp.get("data") or []):
            if p.get("tradingsymbol", "").replace("-EQ", "").upper() == clean_symbol and int(p.get("netqty", 0)) != 0:
                net_qty = int(p.get("netqty", 0))
                order_params = {
                    "variety": "NORMAL",
                    "tradingsymbol": p.get("tradingsymbol", f"{clean_symbol}-EQ"),
                    "symboltoken": str(p.get("symboltoken", "")),
                    "transactiontype": "SELL" if net_qty > 0 else "BUY",
                    "exchange": p.get("exchange", "NSE"),
                    "ordertype": "MARKET",
                    "producttype": p.get("producttype", "INTRADAY"),
                    "duration": "DAY",
                    "price": "0",
                    "quantity": str(abs(net_qty)),
                }
                client.placeOrder(order_params)
                return {"status": "success", "message": f"Exited position of {abs(net_qty)} shares for {clean_symbol}."}

        # Otherwise check delivery holdings
        hold_resp = client.holding()
        for h in (hold_resp.get("data") or []):
            if h.get("tradingsymbol", "").replace("-EQ", "").upper() == clean_symbol and int(h.get("quantity", 0)) > 0:
                qty = int(h.get("quantity", 0))
                order_params = {
                    "variety": "NORMAL",
                    "tradingsymbol": h.get("tradingsymbol", f"{clean_symbol}-EQ"),
                    "symboltoken": str(h.get("symboltoken", "")),
                    "transactiontype": "SELL",
                    "exchange": h.get("exchange", "NSE"),
                    "ordertype": "MARKET",
                    "producttype": "DELIVERY",
                    "duration": "DAY",
                    "price": "0",
                    "quantity": str(qty),
                }
                client.placeOrder(order_params)
                return {"status": "success", "message": f"Sold {qty} delivery shares of {clean_symbol}."}

        raise HTTPException(status_code=404, detail=f"No active position or holding found for {clean_symbol}.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/guard-run")
async def run_automated_portfolio_guard():
    """
    Background endpoint called every 5 mins by cron-job.org during NSE market hours.
    1) Checks user's real Angel One holdings/positions -> sends SELL IMMEDIATELY or WAIT alerts.
    2) Checks Top 100 scanner breakouts -> sends strong BUY alerts.
    """
    from app.api.scanner import scan_top_100_stocks

    portfolio_data = await asyncio.to_thread(_collect_angel_portfolio)
    alerts_sent = []

    for item in portfolio_data["positions"]:
        sym = item["symbol"]
        action = item["ai_action"]
        if action == "SELL IMMEDIATELY":
            msg = (
                f"🚨 <b>SELL IMMEDIATELY: {sym}</b>\n"
                f"• Current Price: ₹{item['current_price']} (Entry: ₹{item['entry_price']})\n"
                f"• P&L: ₹{item['unrealized_pnl']:+.2f} ({item['pnl_percent']:+.2f}%)\n"
                f"• Reason: {item['ai_reason']}"
            )
            if send_telegram_alert(msg, dedupe_key=f"SELL_{sym}"):
                alerts_sent.append(f"SELL:{sym}")
        elif action == "WAIT (RISING)" and item["pnl_percent"] >= 2.0:
            msg = (
                f"📈 <b>HOLD / WAIT (RISING): {sym}</b>\n"
                f"• Price: ₹{item['current_price']} ({item['pnl_percent']:+.2f}%)\n"
                f"• {item['ai_reason']}"
            )
            if send_telegram_alert(msg, dedupe_key=f"WAIT_{sym}"):
                alerts_sent.append(f"WAIT:{sym}")

    # Also scan Top 100 for high-confidence BUY breakouts
    scan_res = await scan_top_100_stocks(mode="BUY_ONLY", top_k=3, scan_both=True, force_refresh=True)
    for pick in scan_res.get("recommendations", [])[:2]:
        if pick.get("z_score", 0) >= 2.1 and pick.get("volume_surge_ratio", 0) >= 1.4:
            sym = pick["symbol"]
            msg = (
                f"🟢 <b>TIME TO BUY: {sym}</b> ({pick['recommended_product']})\n"
                f"• Price: ₹{pick['current_price']} | Z-Score: {pick['z_score']} | Vol: {pick['volume_surge_ratio']}x\n"
                f"• {pick['product_reason']}"
            )
            if send_telegram_alert(msg, dedupe_key=f"BUY_{sym}"):
                alerts_sent.append(f"BUY:{sym}")

    return {
        "status": "ok",
        "holdings_monitored": len(portfolio_data["positions"]),
        "alerts_dispatched": alerts_sent,
    }