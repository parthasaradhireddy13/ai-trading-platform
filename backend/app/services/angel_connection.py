import threading
import time
from typing import Any, Dict, Optional
import pyotp
from SmartApi import SmartConnect
from app.core.logger import logger

_SESSION_LOCK = threading.Lock()
# Keyed by user_id -> {"client": SmartConnect, "ts": float}
_USER_SESSIONS: Dict[str, Dict[str, Any]] = {}
_SESSION_TTL_SECONDS = 3600 * 6  # Refresh every 6 hours


def clear_user_angel_session(user_id: str) -> None:
    """Removes a cached SmartConnect session when a user updates or disconnects keys."""
    with _SESSION_LOCK:
        _USER_SESSIONS.pop(user_id, None)


def get_angel_client_for_profile(
    profile: Optional[Dict[str, Any]],
    force_refresh: bool = False,
) -> Optional[SmartConnect]:
    """Creates or returns a cached SmartConnect session for a specific user's decrypted profile."""
    if not profile:
        return None

    user_id = str(profile.get("user_id", "")).strip()
    api_key = (profile.get("angel_api_key") or "").strip()
    client_code = (profile.get("angel_client_id") or "").strip()
    password = (profile.get("angel_password") or "").strip()
    totp_secret = (profile.get("angel_totp_secret") or "").strip()

    if not all([user_id, api_key, client_code, password, totp_secret]):
        logger.warning(f"Incomplete Angel One credentials for user {user_id or 'unknown'}")
        return None

    now = time.time()
    with _SESSION_LOCK:
        cached = _USER_SESSIONS.get(user_id)
        if (
            not force_refresh
            and cached is not None
            and (now - cached["ts"]) < _SESSION_TTL_SECONDS
        ):
            return cached["client"]

        try:
            obj = SmartConnect(api_key=api_key)
            totp = pyotp.TOTP(totp_secret).now()
            data = obj.generateSession(client_code, password, totp)

            if data and data.get("status"):
                _USER_SESSIONS[user_id] = {"client": obj, "ts": now}
                logger.info(f"angel_one_connected_successfully user={user_id}")
                return obj
            else:
                logger.error(f"Angel One login failed for user={user_id}: {data}")
                return None
        except Exception as e:
            error_str = str(e).lower()
            if any(k in error_str for k in ("getaddrinfo", "timeout", "connection", "max retries")):
                logger.error(f"NETWORK ERROR connecting Angel One for user={user_id}")
            else:
                logger.error(f"ANGEL ONE ERROR for user={user_id}: {e}")
            return None


def get_angel_client(force_refresh: bool = False) -> Optional[SmartConnect]:
    """Backwards-compatible wrapper so legacy imports don't fail on startup."""
    return None