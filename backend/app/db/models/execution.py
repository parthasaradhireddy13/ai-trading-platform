import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

class PaperOrderModel(Base):
    __tablename__ = "paper_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    proposal_id: Mapped[str] = mapped_column(String(36), ForeignKey("trade_proposals.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # BUY or SELL
    
    # Angel One Constraint: Enforce integer for whole shares
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PaperFillModel(Base):
    __tablename__ = "paper_fills"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("paper_orders.id"), nullable=False)
    
    fill_price: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Angel One Constraint: Enforce integer for whole shares
    fill_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Financial tracking parameters
    slippage: Mapped[float] = mapped_column(Float, nullable=False)
    fees: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Strict safety markers to prove these are not real broker fills
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    execution_mode: Mapped[str] = mapped_column(String(20), default="PAPER")
    
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)