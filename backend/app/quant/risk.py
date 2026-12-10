import math
from app.core.config import settings
from app.schemas.quant import RiskParameters


def calculate_long_risk(
    account_equity: float,
    entry_price: float,
    atr: float,
) -> RiskParameters:
    if entry_price <= 0 or atr <= 0 or account_equity <= 0:
        raise ValueError("Prices and equity must be strictly positive.")

    stop_loss = max(0.05, entry_price - (atr * settings.atr_sl_multiplier))
    risk_distance = entry_price - stop_loss
    if risk_distance <= 0:
        raise ValueError("Invalid Stop Loss calculation resulting in negative risk.")

    take_profit = entry_price + (risk_distance * settings.default_risk_reward)
    risk_amount = account_equity * settings.max_risk_per_trade
    raw_position_size = risk_amount / risk_distance

    max_position_value = account_equity * settings.max_portfolio_exposure
    if raw_position_size * entry_price > max_position_value:
        raw_position_size = max_position_value / entry_price

    position_size = math.floor(raw_position_size)
    if position_size < 1:
        position_size = 1 if entry_price <= account_equity else 0

    return RiskParameters(
        entry_price=round(entry_price, 2),
        stop_loss=round(stop_loss, 2),
        take_profit=round(take_profit, 2),
        risk_distance=round(risk_distance, 2),
        risk_amount=round(risk_distance * max(1, position_size), 2),
        position_size=int(position_size),
        risk_reward_ratio=settings.default_risk_reward,
    )


def calculate_short_risk(
    account_equity: float,
    entry_price: float,
    atr: float,
) -> RiskParameters:
    if entry_price <= 0 or atr <= 0 or account_equity <= 0:
        raise ValueError("Prices and equity must be strictly positive.")

    stop_loss = entry_price + (atr * settings.atr_sl_multiplier)
    risk_distance = stop_loss - entry_price
    if risk_distance <= 0:
        raise ValueError("Invalid Stop Loss calculation resulting in negative risk.")

    take_profit = max(0.05, entry_price - (risk_distance * settings.default_risk_reward))
    risk_amount = account_equity * settings.max_risk_per_trade
    raw_position_size = risk_amount / risk_distance

    max_position_value = account_equity * settings.max_portfolio_exposure
    if raw_position_size * entry_price > max_position_value:
        raw_position_size = max_position_value / entry_price

    position_size = math.floor(raw_position_size)
    if position_size < 1:
        position_size = 1 if entry_price <= account_equity else 0

    return RiskParameters(
        entry_price=round(entry_price, 2),
        stop_loss=round(stop_loss, 2),
        take_profit=round(take_profit, 2),
        risk_distance=round(risk_distance, 2),
        risk_amount=round(risk_distance * max(1, position_size), 2),
        position_size=int(position_size),
        risk_reward_ratio=settings.default_risk_reward,
    )