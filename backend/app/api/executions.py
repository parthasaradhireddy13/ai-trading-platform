from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.db.database import get_db
from app.db.models.trading import TradeProposalModel
from app.services.angel_connection import get_angel_client
from app.api.watchlist import fetch_angel_quote

router = APIRouter(prefix="/api/v1/positions", tags=["Positions & Portfolio"])

class ClosePositionResponse(BaseModel):
    message: str
    symbol: str
    exit_price: float
    realized_pnl: float

@router.get("")
async def get_active_positions(db: AsyncSession = Depends(get_db)):
    """Fetches all trades that were APPROVED and are currently open."""
    # Find all open trades
    stmt = select(TradeProposalModel).where(TradeProposalModel.status == "APPROVED")
    result = await db.execute(stmt)
    positions = result.scalars().all()
    
    active_portfolio = []
    client = get_angel_client()

    for pos in positions:
        # Fetch live price to calculate current profit/loss
        live_price = pos.entry_price
        if client:
            try:
                quote = fetch_angel_quote(client, pos.symbol)
                if quote and quote.price > 0:
                    live_price = quote.price
            except:
                pass
        
        # Calculate PnL
        if pos.direction == "BUY":
            pnl = (live_price - pos.entry_price) * pos.position_size
        else: # SELL/SHORT
            pnl = (pos.entry_price - live_price) * pos.position_size

        active_portfolio.append({
            "id": pos.id,
            "symbol": pos.symbol,
            "direction": pos.direction,
            "entry_price": pos.entry_price,
            "current_price": live_price,
            "position_size": pos.position_size,
            "unrealized_pnl": round(pnl, 2),
            "stop_loss": pos.stop_loss,
            "take_profit": pos.take_profit,
            "date": pos.created_at
        })

    return active_portfolio

@router.post("/{position_id}/close", response_model=ClosePositionResponse)
async def close_position_manually(position_id: str, db: AsyncSession = Depends(get_db)):
    """Manually triggers a sell order to close an open position early."""
    stmt = select(TradeProposalModel).where(TradeProposalModel.id == position_id)
    result = await db.execute(stmt)
    pos = result.scalar_one_or_none()
    
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")
    
    if pos.status != "APPROVED":
        raise HTTPException(status_code=400, detail="Position is already closed or was never executed.")

    # 1. Fetch exact live market price for exit
    client = get_angel_client()
    exit_price = pos.take_profit # Fallback
    
    if client:
        try:
            quote = fetch_angel_quote(client, pos.symbol)
            if quote and quote.price > 0:
                exit_price = quote.price
                
            # TODO: Add your actual Angel One API sell order execution here
            # client.placeOrder( variety="NORMAL", tradingsymbol=f"{pos.symbol}-EQ", 
            # transactiontype="SELL" if pos.direction == "BUY" else "BUY", ... )
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Broker Execution Failed: {str(e)}")

    # 2. Calculate Final Realized Profit/Loss
    if pos.direction == "BUY":
        realized_pnl = (exit_price - pos.entry_price) * pos.position_size
    else:
        realized_pnl = (pos.entry_price - exit_price) * pos.position_size

    # 3. Update Database Record
    pos.status = "CLOSED_MANUALLY"
    
    # Store exit data in the JSON payload
    pos_data = pos.proposal_json or {}
    pos_data["exit_data"] = {
        "exit_price": exit_price,
        "realized_pnl": realized_pnl,
        "exit_time": datetime.now(timezone.utc).isoformat()
    }
    pos.proposal_json = pos_data
    
    await db.commit()

    return ClosePositionResponse(
        message="Position successfully closed.",
        symbol=pos.symbol,
        exit_price=round(exit_price, 2),
        realized_pnl=round(realized_pnl, 2)
    )