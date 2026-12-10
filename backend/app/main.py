import traceback
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.executions import router as executions_router
import app.db.models.execution
from app.core.config import settings
from app.core.logger import setup_logging, logger
from app.db.database import engine, Base, get_db

# Import routers
from app.api.analysis import router as analysis_router
import app.db.models.trading
from app.api.execution import router as execution_router
from app.api import portfolio
from app.services.angel_connection import get_angel_client
from app.api.settings import router as settings_router
from app.api.scanner import router as scanner_router
from app.api.watchlist import router as watchlist_router, initialize_token_map

# Initialize logging
setup_logging()

app = FastAPI(
    title="AI Trading Platform",
    description="Multi-Agent AI Trading Research & Paper-Trading API",
    version="1.0.0",
)

# Allow requests from your React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 🚨 GLOBAL HUMAN-READABLE ERROR CATCHER
# ==========================================
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Determine if it's an intentional API error or a raw code crash
    is_http_exc = isinstance(exc, StarletteHTTPException)
    status_code = exc.status_code if is_http_exc else 500
    error_msg = str(exc.detail) if is_http_exc else str(exc)

    clean_message = "An unexpected server error occurred."
    console_reason = error_msg

    # 1. Catch Google AI Rate Limits
    if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
        clean_message = "Google Gemini Free-Tier Limit Hit! Please wait 60 seconds."
        console_reason = "AI API Limit Reached (Wait 1 min)"
        status_code = 429

    # 2. Catch Angel One Rate Limits (AB1021)
    elif "AB1021" in error_msg or "Too many requests" in error_msg or "exceeding access rate" in error_msg:
        clean_message = "Angel One historical data rate limit hit. Please wait a few seconds and retry."
        console_reason = "Angel One SmartAPI Rate Limit (AB1021)"
        status_code = 429

    # 3. Catch Angel One Authentication Errors
    elif "Auth Failed" in error_msg or "Invalid Token" in error_msg:
        clean_message = "Angel One login failed. Check your API keys or TOTP."
        console_reason = "Broker Authentication Failed"

    # 4. Catch Angel One Balance Errors
    elif "Insufficient Funds" in error_msg or "margin" in error_msg.lower():
        clean_message = "Trade rejected by Angel One: Insufficient Funds."
        console_reason = "Not enough cash in Angel One account"

    # 5. Fallback for all other errors
    else:
        clean_message = f"Backend Error: {error_msg}"
        console_reason = error_msg

    # Print a bright, highly visible box in the terminal
    print("\n" + "!" * 70)
    print(" 🚨 SYSTEM ERROR DETECTED 🚨")
    print("-" * 70)
    print(f" Endpoint      : {request.method} {request.url.path}")
    print(f" Error Type    : {type(exc).__name__}")
    print(f" Plain English : {console_reason}")

    # If it's a raw code crash (not a planned HTTPException), print the exact line number!
    if not is_http_exc:
        print("-" * 70)
        print(" 🐛 FULL TRACEBACK FOR DEBUGGING:")
        print(traceback.format_exc())

    print("!" * 70 + "\n")

    # Send the clean message to the React frontend so it doesn't just spin forever
    return JSONResponse(
        status_code=status_code,
        content={"detail": clean_message},
    )


# Register routers
app.include_router(scanner_router, prefix="/api/v1")
app.include_router(analysis_router)
app.include_router(executions_router)
app.include_router(watchlist_router, prefix="/api/v1")
app.include_router(execution_router, prefix="/api/v1")
app.include_router(portfolio.router)
app.include_router(settings_router, prefix="/api/v1")


@app.on_event("startup")
async def on_startup():
    logger.info("application_startup", env=settings.app_env, paper_trading=settings.paper_trading)

    if settings.live_trading:
        logger.warning("LIVE_TRADING_ACTIVE", msg="DANGER: Live trading is enabled. Real orders will be sent to the NSE.")
    else:
        logger.info("PAPER_TRADING_ACTIVE", msg="System is running in safe simulation mode.")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("database_tables_initialized")
    await initialize_token_map()
    # Test Angel One connection on startup
    client = get_angel_client()
    if client:
        logger.info("angel_one_startup_session_verified")
    else:
        logger.warning("angel_one_startup_session_failed_check_credentials")


@app.get("/api/v1/health")
async def health_check():
    return {"status": "ok", "env": settings.app_env}


@app.get("/api/v1/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        logger.error("database_connection_failed", error=str(e))
        raise HTTPException(status_code=503, detail="Database connection failed")