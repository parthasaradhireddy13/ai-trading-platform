from datetime import datetime
from pydantic import BaseModel

class PaperFillResponse(BaseModel):
    fill_id: str
    symbol: str
    side: str
    fill_price: float
    fill_quantity: int  # Updated to integer for whole shares
    slippage: float
    fees: float
    execution_mode: str = "PAPER"
    simulated: bool = True
    timestamp: datetime