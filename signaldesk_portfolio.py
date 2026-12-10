"""Deterministic paper-portfolio risk controls and diagnostics."""
from __future__ import annotations

import numpy as np
import pandas as pd


def assess_trade(
    *,
    portfolio_value: float,
    proposed_value: float,
    existing_position_value: float,
    existing_sector_value: float,
    drawdown: float,
    max_position_fraction: float = 0.10,
    max_sector_fraction: float = 0.25,
    max_drawdown_fraction: float = 0.15,
) -> dict:
    """Return a fail-closed paper-trade decision against explicit risk limits."""
    values = (portfolio_value, proposed_value, existing_position_value, existing_sector_value)
    if any(not np.isfinite(value) for value in values) or portfolio_value <= 0 or proposed_value <= 0:
        return {"approved": False, "reasons": ["Invalid or non-finite portfolio/trade value."]}
    if not np.isfinite(drawdown):
        return {"approved": False, "reasons": ["Drawdown is unavailable; trade blocked."]}
    reasons = []
    if drawdown <= -abs(max_drawdown_fraction):
        reasons.append("Portfolio drawdown limit reached; new risk is blocked.")
    if (existing_position_value + proposed_value) / portfolio_value > max_position_fraction:
        reasons.append("Trade would breach the 10% single-position limit.")
    if (existing_sector_value + proposed_value) / portfolio_value > max_sector_fraction:
        reasons.append("Trade would breach the 25% sector-exposure limit.")
    return {"approved": not reasons, "reasons": reasons}


def portfolio_performance(returns: pd.Series, periods_per_year: int = 252) -> dict:
    """Calculate annualised Sharpe, cumulative return and peak-to-trough drawdown."""
    values = pd.to_numeric(returns, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if len(values) < 2:
        return {"observations": int(len(values)), "sharpe": None, "max_drawdown": None}
    wealth = (1.0 + values).cumprod()
    peaks = wealth.cummax()
    drawdown = wealth / peaks - 1.0
    volatility = float(values.std(ddof=1))
    sharpe = (
        float(values.mean() / volatility * np.sqrt(periods_per_year))
        if volatility > 0 else None
    )
    return {
        "observations": int(len(values)),
        "total_return": float(wealth.iloc[-1] - 1.0),
        "annualized_sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
        "current_drawdown": float(drawdown.iloc[-1]),
        "worst_period_return": float(values.min()),
    }


def stress_test(weights: dict[str, float], shocks: dict[str, float]) -> dict:
    """Estimate a deterministic scenario loss from explicit asset/sector shocks."""
    if not weights:
        return {"estimated_return": 0.0, "contributions": {}}
    contributions = {}
    for key, weight in weights.items():
        shock = float(shocks.get(key, 0.0))
        weight = float(weight)
        if not np.isfinite(weight) or not np.isfinite(shock) or weight < 0:
            raise ValueError("Weights must be finite and non-negative; shocks must be finite.")
        contributions[str(key)] = weight * shock
    if sum(float(weight) for weight in weights.values()) > 1.000001:
        raise ValueError("Portfolio weights cannot exceed 100%.")
    return {
        "estimated_return": float(sum(contributions.values())),
        "contributions": contributions,
        "note": "Scenario estimate only; not a probability or a guarantee.",
    }
