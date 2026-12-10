import os
from fastapi import APIRouter
from pydantic import BaseModel
from dotenv import set_key, load_dotenv

# Force load the .env variables so we know the true state
load_dotenv()

router = APIRouter(prefix="/settings", tags=["Settings"])
ENV_FILE = ".env"

# Read the ACTUAL core engine state from the environment
is_paper_mode = str(os.getenv("PAPER_TRADING", "true")).lower() == "true"

# In-memory settings state synced to reality
app_state = {
    "paper_trading": is_paper_mode,
    "virtual_equity": 100000.0
}

class ModeToggle(BaseModel):
    paper_trading: bool

class ResetEquity(BaseModel):
    amount: float

@router.get("")
def get_settings():
    return app_state

@router.post("/toggle-mode")
def toggle_trading_mode(req: ModeToggle):
    app_state["paper_trading"] = req.paper_trading
    try:
        if os.path.exists(ENV_FILE):
            set_key(ENV_FILE, "PAPER_TRADING", str(req.paper_trading).lower())
    except Exception:
        pass
    return {
        "message": f"Switched to {'PAPER TRADING' if req.paper_trading else 'LIVE TRADING'}",
        "paper_trading": app_state["paper_trading"]
    }

@router.post("/reset-equity")
def reset_virtual_equity(req: ResetEquity):
    app_state["virtual_equity"] = float(req.amount)
    return {
        "message": "Virtual equity reset successfully",
        "virtual_equity": app_state["virtual_equity"]
    }