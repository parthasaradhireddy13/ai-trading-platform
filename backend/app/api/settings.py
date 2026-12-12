import os
import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from app.core.config import settings as app_settings
from app.core.security import (
    get_current_user_id,
    get_user_profile,
    upsert_user_profile,
    encrypt_secret,
)
from app.services.angel_connection import clear_user_angel_session

router = APIRouter(prefix="/settings", tags=["Settings"])
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
BOT_USERNAME = "partha_trade_guard_bot"

# Shared state imported by analysis.py and other modules
app_state = {
    "paper_trading": app_settings.paper_trading,
    "virtual_equity": 100000.0,
}


class BrokerSettingsIn(BaseModel):
    angel_api_key: str | None = None
    angel_client_id: str | None = None
    angel_password: str | None = None
    angel_totp_secret: str | None = None
    trade_budget_inr: float = 5000


@router.get("")
async def get_global_trading_settings():
    return {
        "paper_trading": app_state["paper_trading"],
        "virtual_equity": app_state["virtual_equity"],
    }


@router.post("/toggle-mode")
async def toggle_trading_mode(body: dict):
    is_paper = bool(body.get("paper_trading", True))
    app_state["paper_trading"] = is_paper
    app_settings.paper_trading = is_paper
    app_settings.live_trading = not is_paper
    return {"paper_trading": app_state["paper_trading"]}


@router.post("/reset-equity")
async def reset_virtual_equity(body: dict):
    app_state["virtual_equity"] = float(body.get("amount", 100000.0))
    return {"virtual_equity": app_state["virtual_equity"]}


@router.get("/me")
async def read_my_settings(user_id: str = Depends(get_current_user_id)):
    profile = await get_user_profile(user_id)
    has_broker = bool(
        profile
        and profile.get("angel_api_key")
        and profile.get("angel_client_id")
        and profile.get("angel_password")
        and profile.get("angel_totp_secret")
    )
    return {
        "user_id": user_id,
        "broker_connected": has_broker,
        "angel_client_id_masked": (
            f"***{profile['angel_client_id'][-3:]}"
            if profile and profile.get("angel_client_id")
            else None
        ),
        "telegram_connected": bool(profile and profile.get("telegram_chat_id")),
        "telegram_connect_url": f"https://t.me/{BOT_USERNAME}?start={user_id}",
        "trade_budget_inr": profile["trade_budget_inr"] if profile else 5000,
    }


@router.post("/me")
async def save_my_settings(
    body: BrokerSettingsIn, user_id: str = Depends(get_current_user_id)
):
    update_data: dict = {
        "trade_budget_inr": body.trade_budget_inr,
        "is_active": True,
    }
    if body.angel_api_key:
        update_data["angel_api_key"] = encrypt_secret(body.angel_api_key.strip())
    if body.angel_client_id:
        update_data["angel_client_id"] = encrypt_secret(body.angel_client_id.strip())
    if body.angel_password:
        update_data["angel_password"] = encrypt_secret(body.angel_password.strip())
    if body.angel_totp_secret:
        update_data["angel_totp_secret"] = encrypt_secret(body.angel_totp_secret.strip())

    await upsert_user_profile(user_id, update_data)
    clear_user_angel_session(user_id)
    return {"status": "saved"}


@router.delete("/me/broker")
async def disconnect_broker(user_id: str = Depends(get_current_user_id)):
    await upsert_user_profile(
        user_id,
        {
            "angel_api_key": None,
            "angel_client_id": None,
            "angel_password": None,
            "angel_totp_secret": None,
            "is_active": False,
        },
    )
    clear_user_angel_session(user_id)
    return {"status": "disconnected"}


@router.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    """Receives /start <user_id> automatically when a user clicks Connect Telegram."""
    data = await request.json()
    message = data.get("message", {})
    text = message.get("text", "").strip()
    chat_id = str(message.get("chat", {}).get("id", ""))

    if text.startswith("/start ") and chat_id:
        user_id = text.split(" ", 1)[1].strip()
        if len(user_id) == 36:  # valid Supabase UUID
            await upsert_user_profile(user_id, {"telegram_chat_id": chat_id})
            if TELEGRAM_BOT_TOKEN:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    await client.post(
                        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                        json={
                            "chat_id": chat_id,
                            "text": "✅ <b>Connected!</b> Your private stock alerts and daily summaries are now linked to your account.",
                            "parse_mode": "HTML",
                        },
                    )
    return {"ok": True}