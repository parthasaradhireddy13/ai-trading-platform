import os
import base64
import hashlib
import httpx
from cryptography.fernet import Fernet
from fastapi import Header, HTTPException

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
ENCRYPTION_SECRET = os.getenv("ENCRYPTION_SECRET", "change-this-in-render-immediately")
CRON_SECRET = os.getenv("CRON_SECRET", "")


def _get_fernet() -> Fernet:
    digest = hashlib.sha256(ENCRYPTION_SECRET.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plain_text: str | None) -> str | None:
    if not plain_text:
        return None
    return _get_fernet().encrypt(plain_text.encode("utf-8")).decode("utf-8")


def decrypt_secret(cipher_text: str | None) -> str | None:
    if not cipher_text:
        return None
    return _get_fernet().decrypt(cipher_text.encode("utf-8")).decode("utf-8")


def _supabase_headers() -> dict:
    return {
        "apikey": SUPABASE_SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
        "Content-Type": "application/json",
    }


async def get_current_user_id(authorization: str = Header(None)) -> str:
    """Verifies the user's Supabase access token and returns their UUID."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    token = authorization.split(" ", 1)[1].strip()
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(
            f"{SUPABASE_URL}/auth/v1/user",
            headers={
                "apikey": SUPABASE_SERVICE_ROLE_KEY,
                "Authorization": f"Bearer {token}",
            },
        )
    if res.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return res.json()["id"]


def verify_cron_secret(x_cron_secret: str = Header(None)):
    """Protects /guard-run, /morning-check, and /eod-summary so only cron-job.org can call them."""
    if CRON_SECRET and x_cron_secret != CRON_SECRET:
        raise HTTPException(status_code=403, detail="Unauthorized cron trigger")


async def get_user_profile(user_id: str) -> dict | None:
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(
            f"{SUPABASE_URL}/rest/v1/user_profiles?user_id=eq.{user_id}&select=*",
            headers=_supabase_headers(),
        )
    rows = res.json() if res.status_code == 200 else []
    if not rows:
        return None
    row = rows[0]
    return {
        "user_id": row["user_id"],
        "angel_api_key": decrypt_secret(row.get("angel_api_key")),
        "angel_client_id": decrypt_secret(row.get("angel_client_id")),
        "angel_password": decrypt_secret(row.get("angel_password")),
        "angel_totp_secret": decrypt_secret(row.get("angel_totp_secret")),
        "telegram_chat_id": row.get("telegram_chat_id"),
        "trade_budget_inr": float(row.get("trade_budget_inr") or 5000),
        "is_active": bool(row.get("is_active", True)),
    }


async def get_all_active_profiles() -> list[dict]:
    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.get(
            f"{SUPABASE_URL}/rest/v1/user_profiles?is_active=eq.true&select=*",
            headers=_supabase_headers(),
        )
    rows = res.json() if res.status_code == 200 else []
    profiles = []
    for row in rows:
        profiles.append({
            "user_id": row["user_id"],
            "angel_api_key": decrypt_secret(row.get("angel_api_key")),
            "angel_client_id": decrypt_secret(row.get("angel_client_id")),
            "angel_password": decrypt_secret(row.get("angel_password")),
            "angel_totp_secret": decrypt_secret(row.get("angel_totp_secret")),
            "telegram_chat_id": row.get("telegram_chat_id"),
            "trade_budget_inr": float(row.get("trade_budget_inr") or 5000),
        })
    return profiles


async def upsert_user_profile(user_id: str, payload: dict):
    data = {"user_id": user_id, **payload}
    headers = {**_supabase_headers(), "Prefer": "resolution=merge-duplicates"}
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(
            f"{SUPABASE_URL}/rest/v1/user_profiles",
            headers=headers,
            json=data,
        )
    if res.status_code not in (200, 201):
        raise HTTPException(status_code=500, detail=f"Failed to save profile: {res.text}")