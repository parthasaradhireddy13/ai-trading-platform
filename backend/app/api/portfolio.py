from fastapi import APIRouter, HTTPException
import os
from dotenv import load_dotenv
from app.services.angel_connection import get_angel_client

load_dotenv()

router = APIRouter(prefix="/api/v1/portfolio", tags=["Portfolio"])

@router.get("/positions")
def get_live_positions():
    """Fetches real-time open positions and P&L from Angel One."""
    client = get_angel_client()
    if not client:
        raise HTTPException(status_code=500, detail="Angel One Error: Failed to connect to client.")
    
    try:
        response = client.position()
        positions_data = response.get("data", []) or []
        
        formatted_positions = []
        for p in positions_data:
            qty = int(p.get("netqty", 0))
            if qty == 0:
                continue  # Skip closed/flat positions in open view
                
            entry_price = float(p.get("averageprice", 0.0))
            current_price = float(p.get("ltp", 0.0))
            unrealized_pl = float(p.get("pnl", 0.0))
            
            formatted_positions.append({
                "symbol": p.get("tradingsymbol", "").replace("-EQ", ""),
                "qty": qty,
                "entry_price": entry_price,
                "current_price": current_price,
                "unrealized_pl": unrealized_pl,
                "unrealized_plpc": ((current_price - entry_price) / entry_price * 100) if entry_price > 0 else 0.0,
                "market_value": qty * current_price
            })
        return formatted_positions
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/positions/{symbol}")
def manual_close_position(symbol: str):
    """
    Dynamically squares off / closes an open position on Angel One.
    """
    client = get_angel_client()
    if not client:
        raise HTTPException(status_code=500, detail="Angel One Error: Failed to connect to client.")

    try:
        clean_symbol = symbol.upper().replace("-EQ", "")
        
        # 1. Fetch active positions to get exact token and open quantity
        pos_resp = client.position()
        positions = pos_resp.get("data", []) or []
        
        target_pos = None
        for p in positions:
            if p.get("tradingsymbol", "").replace("-EQ", "") == clean_symbol:
                target_pos = p
                break

        if not target_pos or int(target_pos.get("netqty", 0)) == 0:
            return {"status": "success", "message": f"No open position found for {clean_symbol}."}

        net_qty = int(target_pos.get("netqty", 0))
        symbol_token = str(target_pos.get("symboltoken", "3045"))
        trading_symbol = target_pos.get("tradingsymbol", f"{clean_symbol}-EQ")

        # 2. Determine opposite order action
        close_side = "SELL" if net_qty > 0 else "BUY"
        close_qty = abs(net_qty)

        order_params = {
            "variety": "NORMAL",
            "tradingsymbol": trading_symbol,
            "symboltoken": symbol_token,
            "transactiontype": close_side,
            "exchange": target_pos.get("exchange", "NSE"),
            "ordertype": "MARKET",
            "producttype": target_pos.get("producttype", "INTRADAY"),
            "duration": "DAY",
            "price": "0",
            "quantity": str(close_qty)
        }
        
        client.placeOrder(order_params)
        return {"status": "success", "message": f"Closed position of {close_qty} shares for {clean_symbol}."}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history")
def get_order_history():
    """Fetches past and working orders (Trade History) from Angel One."""
    client = get_angel_client()
    if not client:
        raise HTTPException(status_code=500, detail="Angel One Error: Failed to connect to client.")

    try:
        response = client.orderBook()
        orders_data = response.get("data", []) or []
        
        formatted_orders = []
        for o in orders_data:
            formatted_orders.append({
                "id": o.get("orderid"),
                "symbol": o.get("tradingsymbol", "").replace("-EQ", ""),
                "qty": int(o.get("quantity", 0)),
                "side": o.get("transactiontype", "").upper(),
                "type": o.get("ordertype", "").upper(),
                "status": o.get("status", "").upper(),
                "filled_price": float(o.get("averageprice", 0.0)),
                "submitted_at": o.get("orderupdatetime", "N/A")
            })
        return formatted_orders
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))