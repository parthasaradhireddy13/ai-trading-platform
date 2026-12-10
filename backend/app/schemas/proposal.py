from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class StartAnalysisRequest(BaseModel):
    symbol: str = Field(..., example="RELIANCE", min_length=1, max_length=25)
    exchange: str = Field(default="NSE", example="NSE")
    timeframe: str = Field(default="1Day", example="1Day")
    account_equity: float = Field(default=100000.0, gt=0, description="Virtual account balance")
    trade_mode_filter: Literal["ALL", "BUY_ONLY"] = Field(
        default="ALL",
        description="ALL allows BUY & SELL; BUY_ONLY restricts recommendations to BUY setups"
    )
    preferred_product: Optional[Literal["AUTO", "INTRADAY", "DELIVERY"]] = Field(
        default="AUTO",
        description="AUTO lets AI recommend Intraday vs Delivery"
    )


class AnalysisResponse(BaseModel):
    request_id: str
    symbol: str
    status: str
    proposal: Optional[Dict[str, Any]] = None
    proposal_hash: Optional[str] = None
    errors: List[str] = []
    agent_data: Optional[Dict[str, Any]] = None


class DecisionRequest(BaseModel):
    proposal_hash: str = Field(..., description="SHA-256 hash sent by server when proposal was created")
    reason: Optional[str] = Field(default=None, description="Optional note or rejection reason")
    override_quantity: Optional[int] = Field(default=None, description="Custom share quantity defined by the user")
    product_type: Optional[Literal["INTRADAY", "DELIVERY"]] = Field(
        default=None,
        description="Selected order product type (INTRADAY or DELIVERY)"
    )


class DecisionResponse(BaseModel):
    proposal_id: str
    decision: Literal["APPROVED", "REJECTED"]
    status: str
    message: str
    order_id: Optional[str] = None
    product_type: Optional[str] = None
    timestamp: datetime