"""Deterministic paper-portfolio risk controls and diagnostics."""
from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
import pandas as pd


def _finite_number(value: object) -> bool:
    """Return whether a value can safely be interpreted as a finite number."""
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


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
    """Return a fail-closed paper-trade decision against validated risk limits."""
    amounts = {
        "portfolio value": portfolio_value,
        "proposed trade value": proposed_value,
        "existing position value": existing_position_value,
        "existing sector value": existing_sector_value,
        "drawdown": drawdown,
    }
    if any(not _finite_number(value) for value in amounts.values()):
        return {"approved": False, "reasons": ["A portfolio input is missing, invalid or non-finite."]}
    if float(portfolio_value) <= 0 or float(proposed_value) <= 0:
        return {"approved": False, "reasons": ["Portfolio and proposed trade values must be positive."]}
    if float(existing_position_value) < 0 or float(existing_sector_value) < 0:
        return {"approved": False, "reasons": ["Existing position and sector exposure cannot be negative."]}
    if float(drawdown) > 0:
        return {"approved": False, "reasons": ["Drawdown must be zero or negative; trade blocked."]}

    limits = {
        "max_position_fraction": max_position_fraction,
        "max_sector_fraction": max_sector_fraction,
        "max_drawdown_fraction": max_drawdown_fraction,
    }
    if any(not _finite_number(value) or not 0 <= float(value) <= 1 for value in limits.values()):
        return {"approved": False, "reasons": ["Risk limits must be finite fractions between 0 and 1."]}

    portfolio_value = float(portfolio_value)
    proposed_value = float(proposed_value)
    position_fraction = (float(existing_position_value) + proposed_value) / portfolio_value
    sector_fraction = (float(existing_sector_value) + proposed_value) / portfolio_value
    reasons = []
    if float(drawdown) <= -float(max_drawdown_fraction):
        reasons.append(
            f"Portfolio drawdown limit reached ({max_drawdown_fraction:.1%}); new risk is blocked."
        )
    if position_fraction > float(max_position_fraction):
        reasons.append(
            f"Trade would breach the {max_position_fraction:.1%} single-position limit."
        )
    if sector_fraction > float(max_sector_fraction):
        reasons.append(
            f"Trade would breach the {max_sector_fraction:.1%} sector-exposure limit."
        )
    return {"approved": not reasons, "reasons": reasons}


def portfolio_performance(returns: pd.Series, periods_per_year: int = 252) -> dict:
    """Calculate annualised Sharpe, cumulative return and peak-to-trough drawdown."""
    if (
        isinstance(periods_per_year, bool)
        or not _finite_number(periods_per_year)
        or int(periods_per_year) != periods_per_year
        or int(periods_per_year) <= 0
    ):
        raise ValueError("periods_per_year must be a positive integer.")
    values = pd.to_numeric(returns, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if (values <= -1.0).any():
        raise ValueError("Returns must be greater than -100% to calculate compounded wealth.")
    if len(values) < 2:
        return {
            "observations": int(len(values)),
            "total_return": None,
            "annualized_sharpe": None,
            "max_drawdown": None,
            "current_drawdown": None,
            "worst_period_return": None if values.empty else float(values.min()),
        }
    wealth = (1.0 + values).cumprod()
    peaks = wealth.cummax()
    drawdown = wealth / peaks - 1.0
    volatility = float(values.std(ddof=1))
    sharpe = (
        float(values.mean() / volatility * np.sqrt(int(periods_per_year)))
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
    if not isinstance(weights, Mapping) or not isinstance(shocks, Mapping):
        raise ValueError("Weights and shocks must be mappings.")
    if not weights:
        return {"estimated_return": 0.0, "contributions": {}, "note": "No portfolio weights supplied."}

    contributions = {}
    normalized_weights = {}
    for key, raw_weight in weights.items():
        if not _finite_number(raw_weight):
            raise ValueError("Weights must be finite and non-negative; shocks must be finite.")
        weight = float(raw_weight)
        shock_value = shocks.get(key, 0.0)
        if not _finite_number(shock_value) or weight < 0:
            raise ValueError("Weights must be finite and non-negative; shocks must be finite.")
        shock = float(shock_value)
        if shock < -1.0:
            raise ValueError("A scenario shock cannot be less than -100%.")
        normalized_weights[str(key)] = weight
        contributions[str(key)] = weight * shock

    if sum(normalized_weights.values()) > 1.000001:
        raise ValueError("Portfolio weights cannot exceed 100%.")
    return {
        "estimated_return": float(sum(contributions.values())),
        "contributions": contributions,
        "note": "Scenario estimate only; not a probability or a guarantee.",
    }
