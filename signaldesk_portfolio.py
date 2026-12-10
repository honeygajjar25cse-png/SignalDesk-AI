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

def walk_forward_momentum_backtest(
    prices: pd.DataFrame,
    *,
    lookback_sessions: int = 20,
    rebalance_every: int = 20,
    top_n: int = 10,
    max_weight: float = 0.10,
    transaction_cost_bps: float = 10.0,
) -> dict:
    """Run a point-in-time, long-only momentum backtest with explicit costs.

    Signals use only closing prices available on each rebalance date. New
    holdings earn returns beginning on the following session, preventing
    same-close look-ahead. Unallocated weight remains in cash. Missing daily
    returns for held assets are treated as zero and disclosed in the result.
    """
    required = {"date", "company_code", "close"}
    if not isinstance(prices, pd.DataFrame) or not required.issubset(prices.columns):
        raise ValueError("prices must contain date, company_code and close columns.")
    if prices.empty:
        raise ValueError("prices cannot be empty.")
    integer_settings = (lookback_sessions, rebalance_every, top_n)
    if any(isinstance(v, bool) or not _finite_number(v) or int(v) != v or int(v) <= 0
           for v in integer_settings):
        raise ValueError("Lookback, rebalance interval and top_n must be positive integers.")
    if (not _finite_number(max_weight) or not 0 < float(max_weight) <= 1
            or not _finite_number(transaction_cost_bps)
            or not 0 <= float(transaction_cost_bps) <= 1000):
        raise ValueError("Weight cap must be in (0, 1]; transaction cost must be 0–1000 bps.")

    frame = prices[["date", "company_code", "close"]].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["company_code"] = frame["company_code"].astype(str).str.strip()
    frame["close"] = pd.to_numeric(frame["close"], errors="coerce")
    frame = frame.dropna(subset=["date", "company_code", "close"])
    frame = frame[(frame["company_code"] != "") & np.isfinite(frame["close"]) & (frame["close"] > 0)]
    if frame.empty:
        raise ValueError("No valid price observations remain.")
    pivot = frame.pivot_table(index="date", columns="company_code", values="close", aggfunc="last").sort_index()
    if len(pivot.index) < lookback_sessions + 3 or pivot.shape[1] < 2:
        raise ValueError("Not enough history or companies for a walk-forward backtest.")

    daily_returns = pivot.pct_change(fill_method=None)
    momentum = pivot.pct_change(periods=lookback_sessions, fill_method=None)
    strategy_returns = pd.Series(0.0, index=pivot.index, dtype=float)
    benchmark_returns = daily_returns.mean(axis=1, skipna=True).fillna(0.0)
    previous_weights: dict[str, float] = {}
    rebalance_count = 0
    turnover_total = 0.0
    cost_fraction = float(transaction_cost_bps) / 10000.0
    rebalance_rows = []

    for signal_idx in range(lookback_sessions, len(pivot.index) - 1, rebalance_every):
        signal_date = pivot.index[signal_idx]
        signal = momentum.iloc[signal_idx].replace([np.inf, -np.inf], np.nan).dropna()
        signal = signal[signal > -1.0].sort_values(ascending=False)
        selected = signal.head(int(top_n))
        if selected.empty:
            continue
        per_name_weight = min(float(max_weight), 1.0 / len(selected))
        new_weights = {str(code): per_name_weight for code in selected.index}
        turnover = sum(abs(new_weights.get(code, 0.0) - previous_weights.get(code, 0.0))
                       for code in set(new_weights) | set(previous_weights))
        turnover_total += turnover
        first_return_idx = signal_idx + 1
        next_signal_idx = min(signal_idx + int(rebalance_every), len(pivot.index) - 1)
        for return_idx in range(first_return_idx, next_signal_idx + 1):
            row = daily_returns.iloc[return_idx]
            gross = sum(weight * (0.0 if pd.isna(row.get(code)) else float(row.get(code)))
                        for code, weight in new_weights.items())
            strategy_returns.iloc[return_idx] = gross - (turnover * cost_fraction if return_idx == first_return_idx else 0.0)
        rebalance_rows.append({
            "signal_date": signal_date,
            "holdings": ", ".join(new_weights),
            "invested_weight": float(sum(new_weights.values())),
            "turnover": float(turnover),
            "transaction_cost_bps": float(transaction_cost_bps),
        })
        previous_weights = new_weights
        rebalance_count += 1

    active = strategy_returns.iloc[lookback_sessions + 1:]
    benchmark_active = benchmark_returns.loc[active.index]
    strategy_metrics = portfolio_performance(active)
    benchmark_metrics = portfolio_performance(benchmark_active)
    excess = active - benchmark_active
    return {
        "strategy_returns": active,
        "benchmark_returns": benchmark_active,
        "strategy_metrics": strategy_metrics,
        "benchmark_metrics": benchmark_metrics,
        "excess_return_mean": float(excess.mean()) if len(excess) else None,
        "rebalance_count": int(rebalance_count),
        "average_turnover": float(turnover_total / rebalance_count) if rebalance_count else 0.0,
        "rebalance_log": pd.DataFrame(rebalance_rows),
        "lookback_sessions": int(lookback_sessions),
        "rebalance_every": int(rebalance_every),
        "top_n": int(top_n),
        "max_weight": float(max_weight),
        "transaction_cost_bps": float(transaction_cost_bps),
        "missing_return_policy": "Missing held-asset daily return is treated as zero.",
        "method": "Long-only top-momentum, point-in-time signals; returns start next session; equal-weight universe benchmark; transaction costs deducted at rebalance.",
    }
