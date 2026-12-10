import os
import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from SmartApi import SmartConnect
import pyotp

router = APIRouter(prefix="/trade", tags=["Execution"])

class TradeExecutionRequest(BaseModel):
    symbol: str
    quantity: float
    direction: str  # "BUY" or "SELL"
    entry_price: float = 0.0
    take_profit: float
    stop_loss: float
    paper_trade: bool = True  # Safety toggle to prevent accidental live execution

@router.post("/execute")
def execute_trade(req: TradeExecutionRequest):
    if req.direction not in ["BUY", "SELL"]:
        raise HTTPException(status_code=400, detail="Only BUY or SELL signals can be executed.")

    api_key = os.getenv("ANGEL_API_KEY", "")
    client_id = os.getenv("ANGEL_CLIENT_ID", "")
    password = os.getenv("ANGEL_PASSWORD", "")
    totp_secret = os.getenv("ANGEL_TOTP_SECRET", "")
    
    if not all([api_key, client_id, password, totp_secret]):
        raise HTTPException(status_code=500, detail="Angel One credentials missing in .env")

    # Angel One strictly requires whole integers for share quantities
    safe_quantity = int(req.quantity)
    if safe_quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1 whole share on NSE.")

    # Format the symbol for Angel One (e.g., RELIANCE -> RELIANCE-EQ)
    trading_symbol = f"{req.symbol.upper()}-EQ"
    
    # Note: In a full production script, you must dynamically fetch the 'symboltoken' 
    # from Angel One's instrument JSON. Using a placeholder (3045 = SBIN) for safety.
    symbol_token = "3045" 

    # Angel One expects the target and stop loss as absolute point differences from entry, not exact price targets
    sl_difference = round(abs(req.entry_price - req.stop_loss), 1) if req.entry_price else round(req.stop_loss, 1)
    tp_difference = round(abs(req.entry_price - req.take_profit), 1) if req.entry_price else round(req.take_profit, 1)

    # Construct the ROBO (Bracket) Order for Angel One SmartAPI
    orderparams = {
        "variety": "ROBO", 
        "tradingsymbol": trading_symbol,
        "symboltoken": symbol_token,
        "transactiontype": req.direction.upper(),
        "exchange": "NSE",
        "ordertype": "LIMIT", # ROBO orders require a limit entry price
        "producttype": "BO",  # BO = Bracket Order
        "duration": "DAY",
        "price": str(round(req.entry_price, 1)), 
        "squareoff": str(tp_difference), 
        "stoploss": str(sl_difference),
        "quantity": str(safe_quantity)
    }

    if req.paper_trade:
        # Simulate success to the React frontend
        return {
            "status": "success",
            "message": f"[PAPER] Bracket order placed for {safe_quantity} shares of {trading_symbol}",
            "order_id": f"angel_paper_{uuid.uuid4().hex[:8]}",
            "payload_tested": orderparams
        }

    # LIVE MARKET EXECUTION
    try:
        smartApi = SmartConnect(api_key=api_key)
        totp = pyotp.TOTP(totp_secret).now()
        session_data = smartApi.generateSession(client_id, password, totp)
        
        if not session_data.get('status'):
            raise HTTPException(status_code=401, detail="Angel One Authentication Failed")

        order_id = smartApi.placeOrder(orderparams)
        
        return {
            "status": "success", 
            "message": "Live bracket order placed successfully on NSE",
            "order_id": order_id
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Angel One SmartAPI Error: {str(e)}"
        )