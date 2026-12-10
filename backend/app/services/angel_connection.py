import threading
import time
import pyotp
from SmartApi import SmartConnect
from app.core.config import settings
from app.core.logger import logger

_SESSION_LOCK = threading.Lock()
_CACHED_CLIENT: SmartConnect | None = None
_LAST_LOGIN_TS: float = 0.0
_SESSION_TTL_SECONDS = 3600 * 6  # Refresh every 6 hours


def get_angel_client(force_refresh: bool = False) -> SmartConnect | None:
    global _CACHED_CLIENT, _LAST_LOGIN_TS

    api_key = settings.angel_api_key.get_secret_value()
    client_code = settings.angel_client_id.get_secret_value()
    password = settings.angel_password.get_secret_value()
    totp_secret = settings.angel_totp_secret.get_secret_value()

    if not all([api_key, client_code, password, totp_secret]) or "placeholder" in (
        api_key,
        client_code,
        password,
        totp_secret,
    ):
        logger.error("Missing or placeholder Angel One credentials in .env")
        return None

    now = time.time()
    with _SESSION_LOCK:
        if (
            not force_refresh
            and _CACHED_CLIENT is not None
            and (now - _LAST_LOGIN_TS) < _SESSION_TTL_SECONDS
        ):
            return _CACHED_CLIENT

        try:
            obj = SmartConnect(api_key=api_key)
            totp = pyotp.TOTP(totp_secret).now()
            data = obj.generateSession(client_code, password, totp)

            if data and data.get("status"):
                _CACHED_CLIENT = obj
                _LAST_LOGIN_TS = now
                logger.info("angel_one_connected_successfully")
                return obj
            else:
                logger.error(f"Angel One login failed: {data}")
                return None
        except Exception as e:
            error_str = str(e).lower()
            if any(k in error_str for k in ("getaddrinfo", "timeout", "connection", "max retries")):
                logger.error("NETWORK ERROR: Could not connect to Angel One.")
            else:
                logger.error(f"ANGEL ONE ERROR: {e}")
            return None