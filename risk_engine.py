"""Pure portfolio trade-limit checks for SignalDesk AI."""
from __future__ import annotations

import math
from typing import Any


def evaluate_buy_order(
    trade_cost: float,
    available_cash: float,
    current_stock_value: float,
    current_sector_value: float,
    portfolio_value: float,
    max_stock_exposure_pct: float,
    max_sector_exposure_pct: float,
) -> dict[str, Any]:
    """Check cash, single-stock and sector caps before a simulated buy."""
    values = {
        "trade_cost": trade_cost,
        "available_cash": available_cash,
        "current_stock_value": current_stock_value,
        "current_sector_value": current_sector_value,
        "portfolio_value": portfolio_value,
        "max_stock_exposure_pct": max_stock_exposure_pct,
        "max_sector_exposure_pct": max_sector_exposure_pct,
    }
    numeric = {key: float(value) for key, value in values.items()}
    if not all(math.isfinite(value) for value in numeric.values()):
        raise ValueError("Trade inputs must be finite numbers.")
    if any(numeric[key] < 0 for key in (
        "trade_cost", "available_cash", "current_stock_value",
        "current_sector_value", "portfolio_value",
    )):
        raise ValueError("Trade values cannot be negative.")
    if numeric["portfolio_value"] <= 0:
        raise ValueError("Portfolio value must be greater than zero.")
    for key in ("max_stock_exposure_pct", "max_sector_exposure_pct"):
        if not 0 <= numeric[key] <= 100:
            raise ValueError(f"{key} must be between 0 and 100.")

    projected_stock = numeric["current_stock_value"] + numeric["trade_cost"]
    projected_sector = numeric["current_sector_value"] + numeric["trade_cost"]
    stock_pct = projected_stock / numeric["portfolio_value"] * 100
    sector_pct = projected_sector / numeric["portfolio_value"] * 100
    reasons = []

    if numeric["trade_cost"] > numeric["available_cash"]:
        reasons.append("Trade rejected: insufficient virtual cash.")
    if stock_pct > numeric["max_stock_exposure_pct"] + 1e-9:
        reasons.append(
            f"Trade rejected: projected single-stock exposure is {stock_pct:.1f}%, "
            f"above the {numeric['max_stock_exposure_pct']:.1f}% limit."
        )
    if sector_pct > numeric["max_sector_exposure_pct"] + 1e-9:
        reasons.append(
            f"Trade rejected: projected sector exposure is {sector_pct:.1f}%, "
            f"above the {numeric['max_sector_exposure_pct']:.1f}% limit."
        )

    return {
        "approved": not reasons,
        "reasons": reasons,
        "projected_stock_exposure_pct": stock_pct,
        "projected_sector_exposure_pct": sector_pct,
    }

def evaluate_sell_order(
    quantity_available: float,
    quantity_to_sell: float,
    sale_price: float,
) -> dict[str, Any]:
    """Validate a paper sell before any portfolio state is changed."""
    values = (quantity_available, quantity_to_sell, sale_price)
    if any(isinstance(value, bool) for value in values):
        raise ValueError("Sell inputs must be numeric values, not booleans.")
    try:
        numeric = tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Sell inputs must be numeric values.") from exc
    if not all(math.isfinite(value) for value in numeric):
        raise ValueError("Sell inputs must be finite numbers.")
    available, quantity, price = numeric
    if available <= 0 or quantity <= 0 or price <= 0:
        raise ValueError("Available quantity, sell quantity and price must be greater than zero.")
    if not available.is_integer() or not quantity.is_integer():
        raise ValueError("Paper share quantities must be whole numbers.")
    if quantity > available:
        raise ValueError("Cannot sell more shares than the paper portfolio holds.")
    return {
        "approved": True,
        "quantity": int(quantity),
        "sale_value": quantity * price,
    }
