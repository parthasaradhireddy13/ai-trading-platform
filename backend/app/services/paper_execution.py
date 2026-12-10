import asyncio
import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import logger
from app.db.models.execution import PaperOrderModel, PaperFillModel
from app.db.models.trading import TradeProposalModel
from app.services.angel_connection import get_angel_client


async def simulate_execution(
    db: AsyncSession,
    proposal: TradeProposalModel,
    product_type: str = "DELIVERY",
) -> dict:
    """Simulates realistic NSE paper order execution with slippage and brokerage/STT fees."""
    qty = max(1, int(proposal.position_size))
    side = proposal.direction.upper()
    base_price = float(proposal.entry_price)

    # 0.05% simulated slippage
    slippage_per_share = round(base_price * 0.0005, 2)
    fill_price = round(
        base_price + slippage_per_share if side == "BUY" else base_price - slippage_per_share,
        2,
    )

    turnover = fill_price * qty
    # Approximate NSE charges: Intraday ~0.03%, Delivery ~0.12%
    fee_rate = 0.0003 if product_type.upper() == "INTRADAY" else 0.0012
    fees = round(max(20.0, turnover * fee_rate), 2)

    order = PaperOrderModel(
        id=str(uuid.uuid4()),
        proposal_id=proposal.id,
        symbol=proposal.symbol,
        side=side,
        quantity=qty,
        status="FILLED",
    )
    db.add(order)
    await db.flush()

    fill = PaperFillModel(
        id=str(uuid.uuid4()),
        order_id=order.id,
        fill_price=fill_price,
        fill_quantity=qty,
        slippage=round(slippage_per_share * qty, 2),
        fees=fees,
        simulated=True,
        execution_mode=f"PAPER_{product_type.upper()}",
        timestamp=datetime.now(timezone.utc),
    )
    db.add(fill)
    await db.flush()

    logger.info(
        "paper_order_filled",
        symbol=proposal.symbol,
        side=side,
        qty=qty,
        product_type=product_type,
        fill_price=fill_price,
    )

    return {
        "order_id": order.id,
        "fill_id": fill.id,
        "fill_price": fill_price,
        "fill_quantity": qty,
        "fees": fees,
        "mode": f"PAPER ({product_type.upper()})",
    }


async def execute_live_angel_order(
    proposal: TradeProposalModel,
    symbol_token: str,
    product_type: str = "DELIVERY",
) -> dict:
    """Places a live NSE order on Angel One SmartAPI (INTRADAY or DELIVERY)."""
    client = get_angel_client()
    if not client:
        raise RuntimeError("Angel One session unavailable for live order execution.")

    clean_symbol = proposal.symbol.upper().replace("-EQ", "").replace("NSE:", "")
    trading_symbol = f"{clean_symbol}-EQ"
    qty = max(1, int(proposal.position_size))
    side = proposal.direction.upper()

    # Angel One SmartAPI producttype: 'INTRADAY' (MIS) vs 'DELIVERY' (CNC)
    angel_product = "INTRADAY" if product_type.upper() == "INTRADAY" else "DELIVERY"

    order_params = {
        "variety": "NORMAL",
        "tradingsymbol": trading_symbol,
        "symboltoken": str(symbol_token),
        "transactiontype": side,
        "exchange": "NSE",
        "ordertype": "MARKET",
        "producttype": angel_product,
        "duration": "DAY",
        "price": "0",
        "quantity": str(qty),
    }

    order_id = await asyncio.to_thread(client.placeOrder, order_params)
    if not order_id:
        raise RuntimeError(f"Angel One rejected live {angel_product} order for {trading_symbol}.")

    logger.info(
        "live_angel_order_placed",
        order_id=order_id,
        symbol=trading_symbol,
        side=side,
        qty=qty,
        product_type=angel_product,
    )

    return {
        "order_id": str(order_id),
        "fill_price": float(proposal.entry_price),
        "fill_quantity": qty,
        "mode": f"LIVE ({angel_product})",
    }