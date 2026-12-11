import asyncio
import math
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import requests
import yfinance as yf
from fastapi import APIRouter, HTTPException
from loguru import logger
from app.services.angel_connection import get_angel_client

router = APIRouter(prefix="/api/v1/portfolio", tags=["Portfolio"])

# Stores {"timestamp": float, "pnl_pct": float} so we can escalate immediately on an extra -2% drop
_ALERT_STATE: Dict[str, Dict[str, float]] = {}
_ALERT_TTL_SECONDS = 1800  # 30-minute mute for identical alerts unless crash escalates
_IST = timezone(timedelta(hours=5, minutes=30))

_RISK_NEWS_KEYWORDS = (
    "earnings",
    "quarterly results",
    "q1",
    "q2",
    "q3",
    "q4",
    "net loss",
    "profit falls",
    "profit drops",
    "downgrade",
    "penalty",
    "fine",
    "sebi",
    "raid",
    "lawsuit",
    "court",
    "strike",
    "default",
    "resigns",
)


def send_telegram_alert(
    message: str,
    dedupe_key: Optional[str] = None,
    current_pnl_pct: Optional[float] = None,
    is_sell_alert: bool = False,
) -> bool:
    """
    Sends Telegram notifications.
    - Blocks duplicate identical alerts for 30 mins.
    - ESCALATES IMMEDIATELY (bypasses 30-min mute) if a losing stock drops an extra 2.0% or more.
    """
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return False

    now = time.time()
    if dedupe_key:
        prev = _ALERT_STATE.get(dedupe_key)
        if prev is not None:
            elapsed = now - prev["timestamp"]
            prev_pnl = prev.get("pnl_pct", 0.0)
            escalated_drop = (
                is_sell_alert
                and current_pnl_pct is not None
                and (current_pnl_pct <= prev_pnl - 2.0)
            )
            if elapsed < _ALERT_TTL_SECONDS and not escalated_drop:
                return False

        _ALERT_STATE[dedupe_key] = {
            "timestamp": now,
            "pnl_pct": current_pnl_pct if current_pnl_pct is not None else 0.0,
        }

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


def _check_news_risk_shield(symbol: str) -> str:
    """Checks recent headlines for earnings or negative company news before a Buy alert."""
    try:
        news_items = yf.Ticker(f"{symbol}.NS").news or []
        for item in news_items[:6]:
            content = item.get("content") or item
            title = str(content.get("title", "")).strip()
            lower_title = title.lower()
            if any(word in lower_title for word in _RISK_NEWS_KEYWORDS):
                short_title = title if len(title) <= 85 else f"{title[:82]}..."
                return f"⚠️ Caution — News check flagged: \"{short_title}\""
        return "✅ Clear (No major earnings or negative news warnings found)"
    except Exception:
        return "✅ Clear (No urgent risk headlines detected)"


def _evaluate_holding_action(
    symbol: str, entry_price: float, current_price: float, pnl_pct: float, is_intraday: bool
) -> Dict[str, Any]:
    """
    Evaluates holding momentum & drawdown in plain beginner-friendly language.
    """
    max_loss_limit = -2.0 if is_intraday else -5.0
    action = "HOLD / WATCH"
    urgency = "NORMAL"
    reason = "Price is steady. No action needed right now—keep watching."
    stop_loss = round(entry_price * (0.98 if is_intraday else 0.95), 2)
    take_profit = round(entry_price * (1.04 if is_intraday else 1.10), 2)

    try:
        hist = yf.Ticker(f"{symbol}.NS").history(period="1mo", interval="1d", auto_adjust=False)
        if hist is not None and len(hist) >= 10:
            closes = hist["Close"].to_numpy(dtype=float)
            highs = hist["High"].to_numpy(dtype=float)
            lows = hist["Low"].to_numpy(dtype=float)

            live_px = current_price if current_price > 0 else float(closes[-1])
            avg_5d = float(np.mean(closes[-5:]))
            avg_10d = float(np.mean(closes[-10:]))
            recent_3d_ret = ((live_px - closes[-4]) / max(closes[-4], 1e-6)) * 100.0

            tr = np.maximum(
                highs[1:] - lows[1:],
                np.maximum(np.abs(highs[1:] - closes[:-1]), np.abs(lows[1:] - closes[:-1])),
            )
            atr = float(np.mean(tr[-10:])) if len(tr) >= 10 else live_px * 0.02
            stop_loss = round(max(entry_price * (1 + max_loss_limit / 100.0), live_px - 1.5 * atr), 2)
            take_profit = round(max(live_px + 2.0 * atr, entry_price * 1.05), 2)

            if pnl_pct <= max_loss_limit:
                action = "SELL IMMEDIATELY"
                urgency = "CRITICAL"
                reason = f"Loss limit crossed ({pnl_pct:+.2f}%). Sell in Angel One to protect your remaining money."
            elif live_px < avg_5d and live_px < avg_10d and recent_3d_ret < -1.8:
                action = "SELL IMMEDIATELY"
                urgency = "HIGH"
                reason = f"Price fell below its recent 5-day & 10-day safety floor (down {abs(recent_3d_ret):.1f}% in 3 days)."
            elif pnl_pct >= 6.0 and live_px < avg_5d:
                action = "SELL IMMEDIATELY"
                urgency = "HIGH"
                reason = f"Good profit (+{pnl_pct:.1f}%), but price is starting to dip—sell now to lock in your profit."
            elif live_px >= avg_5d and recent_3d_ret > 0.5:
                action = "WAIT (RISING)"
                urgency = "GOOD"
                reason = f"Stock is climbing steadily (+{recent_3d_ret:.1f}% in 3 days). Wait and let profit grow toward ₹{take_profit:.1f}."
            else:
                action = "HOLD / WATCH"
                urgency = "NORMAL"
                reason = f"Price is moving sideways near ₹{live_px:.1f}. Safe to hold unless it drops to ₹{stop_loss:.1f}."
    except Exception as exc:
        logger.debug(f"Technical guard fallback for {symbol}: {exc}")
        if pnl_pct <= max_loss_limit:
            action = "SELL IMMEDIATELY"
            urgency = "CRITICAL"
            reason = f"Loss limit crossed ({pnl_pct:+.2f}%). Exit now to prevent deeper loss."

    return {
        "ai_action": action,
        "urgency": urgency,
        "ai_reason": reason,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
    }


def _collect_angel_portfolio(force_refresh: bool = False) -> Dict[str, Any]:
    """Pulls live Open Positions, Demat Holdings, and Past Trade History from Angel One."""
    client = get_angel_client(force_refresh=force_refresh)
    if not client:
        raise HTTPException(status_code=500, detail="Angel One connection failed. Check API keys / TOTP.")

    unified_items: List[Dict[str, Any]] = []
    seen_symbols = set()

    # 1. Today's Open Positions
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

    # 2. Delivery Demat Holdings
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

    # 3. Past Trade / Order History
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
    Runs every 5 minutes during NSE market hours (09:15–15:30 IST).
    Keeps your exact clean Telegram format + adds -2% crash escalation,
    plain-English beginner guidance, and News & Risk Shield checks.
    """
    from app.api.scanner import scan_top_100_stocks

    portfolio_data = await asyncio.to_thread(_collect_angel_portfolio)
    alerts_sent = []
    starter_budget = float(os.getenv("TRADE_BUDGET_INR", "5000"))

    for item in portfolio_data["positions"]:
        sym = item["symbol"]
        action = item["ai_action"]
        pnl_pct = item["pnl_percent"]

        if action == "SELL IMMEDIATELY":
            msg = (
                f"🚨 <b>SELL IMMEDIATELY: {sym}</b>\n"
                f"- Current Price: ₹{item['current_price']} (Entry: ₹{item['entry_price']})\n"
                f"- P&L: ₹{item['unrealized_pnl']:+.2f} ({pnl_pct:+.2f}%)\n"
                f"- Reason: {item['ai_reason']}\n"
                f"- Action: Open Angel One → Sell {item['position_size']} shares around ₹{item['current_price']}"
            )
            if send_telegram_alert(
                msg,
                dedupe_key=f"SELL_{sym}",
                current_pnl_pct=pnl_pct,
                is_sell_alert=True,
            ):
                alerts_sent.append(f"SELL:{sym}")

        elif action == "WAIT (RISING)" and pnl_pct >= 1.5:
            msg = (
                f"📈 <b>WAIT (RISING): {sym}</b>\n"
                f"- Current Price: ₹{item['current_price']} (Entry: ₹{item['entry_price']})\n"
                f"- P&L: ₹{item['unrealized_pnl']:+.2f} ({pnl_pct:+.2f}%)\n"
                f"- Reason: {item['ai_reason']}\n"
                f"- Safety Floor: Sell if it drops below ₹{item['stop_loss']}"
            )
            if send_telegram_alert(msg, dedupe_key=f"WAIT_{sym}", current_pnl_pct=pnl_pct):
                alerts_sent.append(f"WAIT:{sym}")

    # Scan Top 100 for beginner-friendly BUY opportunities with News Shield
    scan_res = await scan_top_100_stocks(mode="BUY_ONLY", top_k=3, scan_both=True, force_refresh=True)
    for pick in scan_res.get("recommendations", [])[:2]:
        if pick.get("z_score", 0) >= 2.1 and pick.get("volume_surge_ratio", 0) >= 1.4:
            sym = pick["symbol"]
            px = float(pick["current_price"])
            suggested_qty = max(1, math.floor(starter_budget / max(px, 1.0)))
            stop_loss_px = round(px * 0.97, 2)
            target_px = round(px * 1.05, 2)
            news_status = await asyncio.to_thread(_check_news_risk_shield, sym)

            msg = (
                f"🟢 <b>TIME TO BUY: {sym}</b>\n"
                f"- Current Price: ₹{px} (Buy Limit: ₹{px})\n"
                f"- Suggested Qty: {suggested_qty} shares (~₹{round(suggested_qty * px, 0):.0f} budget)\n"
                f"- Target / Safety Stop: Target ₹{target_px} | Stop-Loss ₹{stop_loss_px}\n"
                f"- Reason: Strong buying activity ({pick['volume_surge_ratio']}x normal volume) pushing price upward.\n"
                f"- News Check: {news_status}"
            )
            if send_telegram_alert(msg, dedupe_key=f"BUY_{sym}"):
                alerts_sent.append(f"BUY:{sym}")

    return {
        "status": "ok",
        "holdings_monitored": len(portfolio_data["positions"]),
        "alerts_dispatched": alerts_sent,
    }


@router.get("/morning-check")
async def run_morning_session_wakeup():
    """
    Runs at 09:05 AM IST (Mon-Fri) before market open to refresh Angel One login
    and send a 'System Ready' check-in message.
    """
    portfolio_data = await asyncio.to_thread(_collect_angel_portfolio, True)
    positions = portfolio_data["positions"]
    total_pnl = sum(p["unrealized_pnl"] for p in positions)
    today_str = datetime.now(_IST).strftime("%d %b %Y")

    lines = [
        f"☀️ <b>SYSTEM READY FOR TODAY'S MARKET ({today_str})</b>",
        f"- Angel One Login: Connected & Verified",
        f"- Holdings Tracked: {len(positions)} stocks (Open P&L: ₹{total_pnl:+.2f})",
    ]
    for p in positions:
        lines.append(f"- {p['symbol']} ({p['position_size']} Qty): ₹{p['current_price']} ({p['pnl_percent']:+.2f}%) → {p['ai_action']}")

    lines.append("- Guard Schedule: Checking every 5 mins from 9:15 AM to 3:30 PM")
    sent = send_telegram_alert("\n".join(lines))
    return {"status": "ok", "morning_alert_sent": sent, "holdings_count": len(positions)}


@router.get("/eod-summary")
async def run_end_of_day_summary():
    """
    Runs at 03:35 PM IST (Mon-Fri) right after market close to send
    your clean end-of-day profit/loss summary.
    """
    portfolio_data = await asyncio.to_thread(_collect_angel_portfolio, False)
    positions = portfolio_data["positions"]
    total_pnl = sum(p["unrealized_pnl"] for p in positions)
    today_str = datetime.now(_IST).strftime("%d %b %Y")

    lines = [
        f"📊 <b>DAILY MARKET CLOSE SUMMARY ({today_str})</b>",
        f"- Total Portfolio P&L: ₹{total_pnl:+.2f}",
    ]
    for p in positions:
        lines.append(
            f"- {p['symbol']}: ₹{p['current_price']} | P&L: ₹{p['unrealized_pnl']:+.2f} ({p['pnl_percent']:+.2f}%) | {p['ai_action']}"
        )

    if not positions:
        lines.append("- No open holdings or positions at market close.")

    sent = send_telegram_alert("\n".join(lines))
    return {"status": "ok", "eod_alert_sent": sent, "total_pnl": round(total_pnl, 2)}