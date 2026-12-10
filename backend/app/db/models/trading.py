import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Float, Integer, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

class AnalysisRunModel(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    
    # Updated default for Angel One
    exchange: Mapped[str] = mapped_column(String(20), default="NSE")
    
    timeframe: Mapped[str] = mapped_column(String(20), default="1Day")
    status: Mapped[str] = mapped_column(String(50), default="INITIATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TradeProposalModel(Base):
    __tablename__ = "trade_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    request_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    
    # Financial snapshot
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    stop_loss: Mapped[float] = mapped_column(Float, nullable=False)
    take_profit: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Angel One Constraint: Enforce integer for whole shares
    position_size: Mapped[int] = mapped_column(Integer, nullable=False)
    
    risk_amount: Mapped[float] = mapped_column(Float, nullable=False)
    risk_reward_ratio: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Full proposal payload & cryptographic verification hash
    proposal_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    proposal_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    
    # Workflow status: PENDING_HUMAN_APPROVAL, APPROVED, REJECTED, EXPIRED
    status: Mapped[str] = mapped_column(String(50), default="PENDING_HUMAN_APPROVAL", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class HumanDecisionModel(Base):
    __tablename__ = "human_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    proposal_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)  # "APPROVE" or "REJECT"
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)