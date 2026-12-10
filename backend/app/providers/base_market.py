from abc import ABC, abstractmethod
from datetime import datetime
from app.schemas.market import MarketDataResponse

class MarketDataProvider(ABC):
    """
    Abstract base class for all market data providers.
    Enforces a strict contract so the system is never locked into one broker.
    """
    
    @abstractmethod
    async def get_historical_bars(
        self, 
        symbol: str, 
        timeframe: str, 
        start: datetime, 
        end: datetime,
        exchange: str = "NSE"
    ) -> MarketDataResponse:
        """Fetch historical OHLCV data and normalize it to MarketDataResponse."""
        pass