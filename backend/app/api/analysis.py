import hashlib
import json
import uuid
import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import logger
from app.core.security import get_current_user_id, get_user_profile
from app.db.database import get_db
from app.db.models.trading import AnalysisRunModel, HumanDecisionModel, TradeProposalModel
from app.graph.builder import trading_graph
from app.providers.angel import resolve_nse_token
from app.services.angel_connection import get_angel_client_for_profile
from app.services.paper_execution import simulate_execution, execute_live_angel_order
from app.api.settings import app_state
from app.api.watchlist import MASTER_TOKEN_MAP, initialize_token_map, fetch_angel_quote
from app.schemas.proposal import AnalysisResponse, DecisionRequest, DecisionResponse, StartAnalysisRequest

router = APIRouter(prefix="/api/v1", tags=["Analysis & Proposals"])


def to_dict(data: Any) -> Dict[str, Any]:
    if data is None:
        return {}
    if hasattr(data, "model_dump"):
        return data.model_dump()
    if hasattr(data, "dict"):
        return data.dict()
    if isinstance(data, dict):
        return data
    return {}


@router.post("/analysis", response_model=AnalysisResponse)
async def trigger_analysis(
    req: StartAnalysisRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    request_id = str(uuid.uuid4())
    logger.info("analysis_requested", request_id=request_id, symbol=req.symbol, user_id=user_id)

    user_profile = await get_user_profile(user_id)

    run_record = AnalysisRunModel(
        id=request_id,
        symbol=req.symbol.upper(),
        exchange=req.exchange,
        timeframe=req.timeframe,
        status="IN_PROGRESS",
    )
    db.add(run_record)
    await db.commit()

    initial_state = {
        "request_id": request_id,
        "symbol": req.symbol.upper(),
        "exchange": req.exchange,
        "timeframe": req.timeframe,
        "account_equity": req.account_equity,
        "trade_mode_filter": req.trade_mode_filter,
        "user_profile": user_profile,
        "market_data": None,
        "news": [],
        "indicators": None,
        "patterns": [],
        "risk": None,
        "sentiment": None,
        "signal": None,
        "signal_rationale": [],
        "proposal": None,
        "proposal_hash": None,
        "errors": [],
        "status": "INITIALIZED",
    }

    config = {"configurable": {"thread_id": request_id}}
    final_state = await trading_graph.ainvoke(initial_state, config=config)

    if final_state.get("errors") and not final_state.get("proposal"):
        run_record.status = "FAILED"
        await db.commit()
        return AnalysisResponse(
            request_id=request_id,
            symbol=req.symbol.upper(),
            status="FAILED",
            errors=final_state.get("errors") or [],
        )

    proposal_data = to_dict(final_state.get("proposal"))
    risk_info = to_dict(proposal_data.get("risk"))
    market_data = to_dict(final_state.get("market_data"))

    if len(MASTER_TOKEN_MAP) < 100:
        await initialize_token_map()

    real_price = 0.0
    client = get_angel_client_for_profile(user_profile)
    clean_symbol = req.symbol.upper().replace("-EQ", "").replace("NSE:", "").replace("BSE:", "")

    if client:
        for attempt in range(3):
            try:
                quote_data = await asyncio.to_thread(fetch_angel_quote, client, clean_symbol)
                if quote_data and quote_data.price > 0:
                    real_price = float(quote_data.price)
                    break
            except Exception as e:
                logger.warning(f"Angel One fetch attempt {attempt+1} failed: {e}")
                await asyncio.sleep(0.5)

    if real_price == 0.0:
        real_price = float(proposal_data.get("entry_price") or 0.0)

    if real_price == 0.0:
        raise HTTPException(
            status_code=400,
            detail=f"CRITICAL ERROR: Angel One failed to return a live price for {clean_symbol}. Make sure your Angel One keys are saved in Broker Keys.",
        )

    entry_price = real_price
    direction = proposal_data.get("direction", "HOLD").upper()

    if direction in ["BUY", "SELL"]:
        risk_distance = float(risk_info.get("risk_distance") or (entry_price * 0.02))
        stop_loss = entry_price - risk_distance if direction == "BUY" else entry_price + risk_distance
        take_profit = entry_price + (risk_distance * 2.0) if direction == "BUY" else entry_price - (risk_distance * 2.0)
    else:
        stop_loss = 0.0
        take_profit = 0.0

    # Apply user's preferred product override if explicitly set to INTRADAY or DELIVERY
    if req.preferred_product in ("INTRADAY", "DELIVERY"):
        if direction == "SELL" and req.preferred_product == "DELIVERY":
            proposal_data["recommended_product"] = "INTRADAY"
            proposal_data["product_reason"] = "Short SELL on NSE requires Intraday (MIS); auto-adjusted from Delivery."
        else:
            proposal_data["recommended_product"] = req.preferred_product

    market_data["current_price"] = real_price
    proposal_data["entry_price"] = round(entry_price, 2)
    proposal_data["stop_loss"] = round(stop_loss, 2)
    proposal_data["take_profit"] = round(take_profit, 2)
    proposal_data["execution_mode"] = "PAPER" if app_state.get("paper_trading", True) else "LIVE"

    if "risk" in proposal_data:
        proposal_data["risk"]["entry_price"] = round(entry_price, 2)
        proposal_data["risk"]["stop_loss"] = round(stop_loss, 2)
        proposal_data["risk"]["take_profit"] = round(take_profit, 2)

    # Recompute canonical SHA-256 hash AFTER final price/product updates so approval never fails hash check
    canonical_json = json.dumps(proposal_data, sort_keys=True, default=str)
    proposal_hash = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    proposal_record = TradeProposalModel(
        id=request_id,
        request_id=request_id,
        symbol=req.symbol.upper(),
        direction=direction,
        entry_price=entry_price,
        stop_loss=stop_loss,
        take_profit=take_profit,
        position_size=int(risk_info.get("position_size") or 0) if direction in ["BUY", "SELL"] else 0,
        risk_amount=float(risk_info.get("risk_amount") or 0.0) if direction in ["BUY", "SELL"] else 0.0,
        risk_reward_ratio=float(risk_info.get("risk_reward_ratio") or 0.0) if direction in ["BUY", "SELL"] else 0.0,
        proposal_json=proposal_data,
        proposal_hash=proposal_hash,
        status="PENDING_HUMAN_APPROVAL",
    )

    run_record.status = "PENDING_HUMAN_APPROVAL"
    db.add(proposal_record)
    await db.commit()

    agent_memory = {
        "market_data": market_data,
        "news": [to_dict(n) for n in (final_state.get("news") or [])],
        "indicators": to_dict(final_state.get("indicators")),
        "patterns": [to_dict(p) for p in (final_state.get("patterns") or [])],
        "drift_metrics": final_state.get("drift_metrics") or {},
        "sentiment": to_dict(final_state.get("sentiment")),
        "signal": final_state.get("signal"),
        "signal_rationale": final_state.get("signal_rationale") or [],
    }

    return AnalysisResponse(
        request_id=request_id,
        symbol=req.symbol.upper(),
        status="PENDING_HUMAN_APPROVAL",
        proposal=proposal_data,
        proposal_hash=proposal_hash,
        errors=final_state.get("errors") or [],
        agent_data=agent_memory,
    )


@router.get("/proposals/{proposal_id}")
async def get_proposal(proposal_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(TradeProposalModel).where(TradeProposalModel.id == proposal_id)
    result = await db.execute(stmt)
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {
        "proposal_id": proposal.id,
        "symbol": proposal.symbol,
        "direction": proposal.direction,
        "status": proposal.status,
        "proposal_hash": proposal.proposal_hash,
        "proposal": proposal.proposal_json,
        "created_at": proposal.created_at,
    }


@router.post("/proposals/{proposal_id}/approve", response_model=DecisionResponse)
async def approve_proposal(
    proposal_id: str,
    req: DecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(TradeProposalModel).where(TradeProposalModel.id == proposal_id)
    result = await db.execute(stmt)
    proposal = result.scalar_one_or_none()

    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.status != "PENDING_HUMAN_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Current status: {proposal.status}")
    if proposal.proposal_hash != req.proposal_hash:
        proposal.status = "STALE_REJECTED"
        await db.commit()
        raise HTTPException(status_code=409, detail="STALE_PROPOSAL: Hash mismatch.")

    override_qty = getattr(req, "override_quantity", None)
    if override_qty is not None and override_qty > 0:
        proposal.position_size = int(override_qty)

    chosen_product = (
        req.product_type
        or (proposal.proposal_json or {}).get("recommended_product")
        or "DELIVERY"
    ).upper()

    if proposal.direction == "SELL" and chosen_product == "DELIVERY":
        chosen_product = "INTRADAY"

    updated_json = dict(proposal.proposal_json or {})
    if "risk" in updated_json:
        updated_json["risk"]["position_size"] = int(proposal.position_size)
    updated_json["position_size"] = int(proposal.position_size)
    updated_json["selected_product"] = chosen_product
    proposal.proposal_json = updated_json

    is_paper = app_state.get("paper_trading", True)
    if is_paper:
        exec_res = await simulate_execution(db, proposal, product_type=chosen_product)
    else:
        token = resolve_nse_token(proposal.symbol)
        if not token:
            raise HTTPException(status_code=400, detail=f"Cannot find NSE token for {proposal.symbol}")
        exec_res = await execute_live_angel_order(proposal, token, product_type=chosen_product)

    proposal.status = "APPROVED"
    db.add(HumanDecisionModel(proposal_id=proposal.id, decision="APPROVE", rejection_reason=None))
    await db.commit()

    return DecisionResponse(
        proposal_id=proposal.id,
        decision="APPROVED",
        status="APPROVED",
        message=f"Executed {proposal.direction} {proposal.position_size} {proposal.symbol} ({chosen_product}).",
        order_id=exec_res.get("order_id"),
        product_type=chosen_product,
        timestamp=datetime.now(timezone.utc),
    )


@router.post("/proposals/{proposal_id}/reject", response_model=DecisionResponse)
async def reject_proposal(
    proposal_id: str,
    req: DecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(TradeProposalModel).where(TradeProposalModel.id == proposal_id)
    result = await db.execute(stmt)
    proposal = result.scalar_one_or_none()

    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.status != "PENDING_HUMAN_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Current status: {proposal.status}")

    proposal.status = "REJECTED"
    db.add(HumanDecisionModel(proposal_id=proposal.id, decision="REJECT", rejection_reason=req.reason or "Rejected by user"))
    await db.commit()

    return DecisionResponse(
        proposal_id=proposal.id,
        decision="REJECTED",
        status="REJECTED",
        message="Workflow terminated.",
        timestamp=datetime.now(timezone.utc),
    )