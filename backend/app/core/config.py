from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr

class Settings(BaseSettings):
    app_env: str = "production"
    
    # DB & Cache
    database_url: str = "sqlite+aiosqlite:///./trading.db"
    redis_url: str = "redis://localhost:6379/0"

    # AI
    gemini_api_key: SecretStr = SecretStr("placeholder")
    gemini_model: str = "gemini-2.5-flash"

    # Data Providers
    # Angel One credentials (Replaces Alpaca)
    angel_api_key: SecretStr = SecretStr("placeholder")
    angel_client_id: SecretStr = SecretStr("placeholder")
    angel_password: SecretStr = SecretStr("placeholder")
    angel_totp_secret: SecretStr = SecretStr("placeholder")

    finnhub_api_key: SecretStr = SecretStr("placeholder")

    # Risk & Workflow Parameters
    max_risk_per_trade: float = 0.01
    max_portfolio_exposure: float = 0.20
    default_risk_reward: float = 2.0
    atr_sl_multiplier: float = 1.5
    max_data_age_seconds: int = 300
    proposal_expiry_seconds: int = 600

    # Safety Gates - Live Trading Enabled
    paper_trading: bool = False
    live_trading: bool = True

    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8", 
        extra="ignore"
    )

settings = Settings()