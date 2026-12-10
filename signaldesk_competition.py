"""Competition-safe, point-in-time research utilities.

This module deliberately accepts anonymised competition data only. It never
calls an external market-data provider and never attempts to identify entities.
The default target is 20 trading observations of excess return versus an
equal-weighted anonymised-market proxy. If the organiser supplies a benchmark
series, the caller must map it explicitly before using this proxy.
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd


ALIASES = {
    "date": {"date", "datetime", "timestamp", "tradedate", "tradingdate"},
    "company": {"company", "companycode", "companyid", "entity", "entitycode", "code"},
    "close": {"close", "adjclose", "adjustedclose", "closingprice", "price"},
    "volume": {"volume", "vol", "tradedvolume", "totalvolume"},
    "sector": {"sector", "industry", "industrygroup", "sectorname"},
    "benchmark": {"benchmark", "benchmarkclose", "indexclose", "marketindex", "indexprice"},
}


class CompetitionDataError(ValueError):
    """Raised when a competition dataset cannot safely support an analysis."""


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def infer_price_columns(columns) -> dict[str, str | None]:
    """Suggest columns; the user must confirm the mapping before analysis."""
    result = {}
    for field, aliases in ALIASES.items():
        result[field] = next(
            (column for column in columns if _key(column) in aliases), None
        )
    return result


def prepare_anonymised_prices(
    frame: pd.DataFrame,
    date_column: str,
    company_column: str,
    close_column: str,
    volume_column: str | None = None,
    sector_column: str | None = None,
    benchmark_column: str | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Validate and normalize the organiser's anonymised price panel."""
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise CompetitionDataError("The uploaded price dataset is empty.")
    if len({date_column, company_column, close_column}) != 3:
        raise CompetitionDataError("Date, company-code and close columns must be different.")
    for column in (date_column, company_column, close_column):
        if column not in frame.columns:
            raise CompetitionDataError(f"Required column not found: {column}")
    for optional_column in (volume_column, sector_column, benchmark_column):
        if optional_column and optional_column not in frame.columns:
            raise CompetitionDataError(f"Optional column not found: {optional_column}")
    required_columns = {date_column, company_column, close_column}
    if any(column in required_columns for column in (volume_column, sector_column, benchmark_column) if column):
        raise CompetitionDataError("Optional volume/sector/benchmark columns must differ from required columns.")
    optional_selected = [column for column in (volume_column, sector_column, benchmark_column) if column]
    if len(optional_selected) != len(set(optional_selected)):
        raise CompetitionDataError("Optional volume, sector and benchmark columns must be different.")

    selected_columns = [date_column, company_column, close_column]
    if volume_column and volume_column not in selected_columns:
        selected_columns.append(volume_column)
    if sector_column and sector_column not in selected_columns:
        selected_columns.append(sector_column)
    if benchmark_column and benchmark_column not in selected_columns:
        selected_columns.append(benchmark_column)
    data = frame[selected_columns].copy()
    original_rows = len(data)
    rename = {
        date_column: "date",
        company_column: "company_code",
        close_column: "close",
    }
    if volume_column:
        rename[volume_column] = "volume"
    if sector_column:
        rename[sector_column] = "sector"
    if benchmark_column:
        rename[benchmark_column] = "benchmark_close"
    data = data.rename(columns=rename)
    data["date"] = pd.to_datetime(data["date"], errors="coerce", utc=True)
    data["company_code"] = data["company_code"].astype("string").str.strip()
    data["close"] = pd.to_numeric(data["close"], errors="coerce")
    if "volume" in data.columns:
        data["volume"] = pd.to_numeric(data["volume"], errors="coerce")
        data.loc[(data["volume"] < 0) | ~np.isfinite(data["volume"]), "volume"] = np.nan
    invalid_volume = int(data["volume"].isna().sum()) if "volume" in data.columns else 0
    if "volume" in data.columns and data["volume"].notna().mean() < 0.80:
        data = data.drop(columns=["volume"])
    if "benchmark_close" in data.columns:
        data["benchmark_close"] = pd.to_numeric(data["benchmark_close"], errors="coerce")
        data.loc[(data["benchmark_close"] <= 0) | ~np.isfinite(data["benchmark_close"]), "benchmark_close"] = np.nan
        benchmark_conflicts = data.groupby("date")["benchmark_close"].nunique(dropna=True)
        if (benchmark_conflicts > 1).any():
            raise CompetitionDataError("The selected benchmark column has conflicting values within the same date.")
        data["benchmark_close"] = data.groupby("date")["benchmark_close"].transform("first")
        invalid_benchmark = int(data["benchmark_close"].isna().sum())
        if data["benchmark_close"].notna().sum() == 0:
            raise CompetitionDataError("The selected benchmark column contains no valid positive values.")
    else:
        invalid_benchmark = 0
    if "sector" in data.columns:
        data["sector"] = data["sector"].astype("string").str.strip().fillna("Unclassified")
        data.loc[data["sector"] == "", "sector"] = "Unclassified"

    invalid_date = int(data["date"].isna().sum())
    unsafe_company = data["company_code"].str.lstrip().str.startswith(("=", "+", "-", "@"), na=False)
    invalid_company = int((data["company_code"].isna() | (data["company_code"] == "") | unsafe_company | (data["company_code"].str.len() > 32)).sum())
    invalid_price = int((data["close"].isna() | ~np.isfinite(data["close"]) | (data["close"] <= 0)).sum())

    valid = data[
        data["date"].notna()
        & data["company_code"].notna()
        & (data["company_code"] != "")
        & ~unsafe_company
        & (data["company_code"].str.len() <= 32)
        & data["close"].notna()
        & np.isfinite(data["close"])
        & (data["close"] > 0)
    ].copy()

    before_dedupe = len(valid)
    valid = valid.sort_values(["company_code", "date"]).drop_duplicates(
        ["company_code", "date"], keep="last"
    )
    duplicates_removed = before_dedupe - len(valid)
    valid["date"] = valid["date"].dt.tz_convert(None)
    valid = valid.sort_values(["date", "company_code"]).reset_index(drop=True)
    official_benchmark_used = (
        "benchmark_close" in valid.columns and valid["benchmark_close"].notna().any()
    )
    if benchmark_column and not official_benchmark_used:
        raise CompetitionDataError("No valid benchmark observations remain after price validation.")

    company_count = int(valid["company_code"].nunique())
    dates = int(valid["date"].nunique())
    if company_count < 2:
        raise CompetitionDataError(
            "At least two anonymised company codes are required to build a market-relative benchmark."
        )
    if dates < 80:
        raise CompetitionDataError(
            "At least 80 distinct market dates are required for a meaningful 20-session evaluation."
        )

    profile = {
        "input_rows": int(original_rows),
        "valid_rows": int(len(valid)),
        "invalid_dates": invalid_date,
        "invalid_company_codes": invalid_company,
        "invalid_or_nonpositive_prices": invalid_price,
        "missing_or_invalid_volume_rows": invalid_volume,
        "volume_used": "volume" in valid.columns,
        "official_benchmark_used": bool(official_benchmark_used),
        "invalid_benchmark_rows": invalid_benchmark,
        "benchmark_method": "Organiser-provided benchmark series" if official_benchmark_used else "Equal-weighted anonymised-company market proxy",
        "sector_used": "sector" in valid.columns,
        "sector_count": int(valid["sector"].nunique()) if "sector" in valid.columns else None,
        "sector_conflicting_companies": (
            int((valid.groupby("company_code")["sector"].nunique() > 1).sum())
            if "sector" in valid.columns else 0
        ),
        "duplicates_removed": int(duplicates_removed),
        "company_count": company_count,
        "date_count": dates,
        "first_date": valid["date"].min().date().isoformat(),
        "last_date": valid["date"].max().date().isoformat(),
    }
    return valid, profile


def _features(prices: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for company, group in prices.groupby("company_code", sort=False):
        group = group.sort_values("date").copy()
        close = group["close"].astype(float)
        returns = close.pct_change()
        block = pd.DataFrame({
            "date": group["date"].values,
            "company_code": company,
            "momentum_5": close.pct_change(5).values,
            "momentum_20": close.pct_change(20).values,
            "momentum_60": close.pct_change(60).values,
            "volatility_20": returns.rolling(20).std().values,
            "sma_gap": (close.rolling(20).mean() / close.rolling(50).mean() - 1).values,
            "company_forward_return": (close.shift(-20) / close - 1).values,
            "outcome_date": group["date"].shift(-20).values,
        })
        if "volume" in group.columns:
            volume = pd.to_numeric(group["volume"], errors="coerce")
            volume_mean = volume.rolling(20).mean()
            volume_std = volume.rolling(20).std().replace(0, np.nan)
            volume_zscore = ((volume - volume_mean) / volume_std).replace([np.inf, -np.inf], np.nan).fillna(0.0)
            volume_ratio = (volume / volume_mean - 1).replace([np.inf, -np.inf], np.nan).fillna(0.0)
            block["volume_zscore_20"] = volume_zscore.values
            block["volume_ratio_20"] = volume_ratio.values
        parts.append(block)
    panel = pd.concat(parts, ignore_index=True)

    # Prefer the organiser index when supplied; otherwise use a disclosed equal-weighted proxy.
    if "benchmark_close" in prices.columns:
        benchmark_price_series = prices.groupby("date")["benchmark_close"].first().dropna().sort_index()
        benchmark_method = "Organiser-provided benchmark series"
    else:
        daily = prices.sort_values(["company_code", "date"]).copy()
        daily["daily_return"] = daily.groupby("company_code")["close"].pct_change()
        market_daily = daily.groupby("date")["daily_return"].mean().fillna(0.0).sort_index()
        benchmark_price_series = (1.0 + market_daily).cumprod()
        benchmark_method = "Equal-weighted anonymised-company market proxy"
    benchmark_price_map = benchmark_price_series.to_dict()
    benchmark_start = panel["date"].map(benchmark_price_map)
    benchmark_end = panel["outcome_date"].map(benchmark_price_map)
    panel["market_forward_return"] = benchmark_end / benchmark_start - 1.0
    panel.attrs["benchmark_method"] = benchmark_method
    panel["excess_return"] = (
        panel["company_forward_return"] - panel["market_forward_return"]
    )
    panel["label"] = (panel["excess_return"] > 0).astype(float)
    panel = panel.replace([np.inf, -np.inf], np.nan)
    return panel


def _fit_logistic(x: np.ndarray, y: np.ndarray, steps: int = 180):
    means = np.mean(x, axis=0)
    scales = np.std(x, axis=0)
    scales = np.where(scales < 1e-8, 1.0, scales)
    z = np.clip((x - means) / scales, -8, 8)
    design = np.column_stack([np.ones(len(z)), z])
    weights = np.zeros(design.shape[1], dtype=float)
    for _ in range(steps):
        logits = np.clip(design @ weights, -20, 20)
        probs = 1.0 / (1.0 + np.exp(-logits))
        grad = (design.T @ (probs - y)) / len(y)
        grad[1:] += 0.03 * weights[1:]
        weights -= 0.06 * grad
    return means, scales, weights


def _predict(model, x: np.ndarray) -> np.ndarray:
    means, scales, weights = model
    z = np.clip((x - means) / scales, -8, 8)
    design = np.column_stack([np.ones(len(z)), z])
    logits = np.clip(design @ weights, -20, 20)
    return 1.0 / (1.0 + np.exp(-logits))



def _fit_platt_calibrator(probabilities: np.ndarray, outcomes: np.ndarray):
    """Fit a 1-D logistic calibration map on matured out-of-fold forecasts only."""
    p = np.clip(np.asarray(probabilities, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(outcomes, dtype=float)
    if len(p) < 100 or len(np.unique(y)) < 2:
        return None
    logits = np.log(p / (1.0 - p)).reshape(-1, 1)
    return _fit_logistic(logits, y, steps=300)


def _apply_platt_calibrator(model, probabilities: np.ndarray) -> np.ndarray:
    """Apply a previously fitted Platt map without refitting on evaluation data."""
    p = np.clip(np.asarray(probabilities, dtype=float), 1e-6, 1 - 1e-6)
    logits = np.log(p / (1.0 - p)).reshape(-1, 1)
    return _predict(model, logits)

def _cluster_bootstrap_brier_interval(
    probabilities: np.ndarray,
    outcomes: np.ndarray,
    origin_dates: list[str],
    *,
    iterations: int = 500,
    seed: int = 20261210,
) -> dict | None:
    """Descriptive percentile interval resampling whole forecast-origin dates."""
    p = np.asarray(probabilities, dtype=float)
    y = np.asarray(outcomes, dtype=float)
    if len(p) != len(y) or len(p) != len(origin_dates):
        raise ValueError("Probabilities, outcomes and origin dates must have equal lengths.")
    groups: dict[str, np.ndarray] = {}
    for date in sorted(set(origin_dates)):
        groups[date] = np.flatnonzero(np.asarray(origin_dates, dtype=object) == date)
    if len(groups) < 10:
        return None
    dates = list(groups)
    rng = np.random.default_rng(seed)
    scores = np.empty(iterations, dtype=float)
    for iteration in range(iterations):
        sampled_dates = rng.choice(dates, size=len(dates), replace=True)
        sampled_indices = np.concatenate([groups[date] for date in sampled_dates])
        scores[iteration] = float(np.mean((p[sampled_indices] - y[sampled_indices]) ** 2))
    lower, upper = np.quantile(scores, [0.025, 0.975])
    return {
        "lower": float(lower),
        "upper": float(upper),
        "forecast_origin_clusters": int(len(groups)),
        "bootstrap_iterations": int(iterations),
        "method": "Percentile bootstrap resampling complete forecast-origin date clusters.",
        "warning": (
            "Descriptive interval only. Shared companies and overlapping 20-session "
            "outcomes can still create serial dependence across forecast origins."
        ),
    }


def evaluate_and_forecast(
    prices: pd.DataFrame,
    horizon_sessions: int = 20,
    minimum_training_rows: int = 100,
    maximum_training_rows: int = 5000,
) -> dict:
    """Evaluate chronologically and forecast the latest cross-section.

    No sample is used for training until its complete 20-session outcome date
    is earlier than the prediction date. Probabilities are raw logistic outputs;
    calibration is measured, not assumed.
    """
    if horizon_sessions != 20:
        raise CompetitionDataError("The competition forecast horizon is fixed at 20 trading sessions.")
    required = {"date", "company_code", "close"}
    if not required.issubset(prices.columns):
        raise CompetitionDataError("Prices must contain date, company_code and close columns.")

    panel = _features(prices)
    features = ["momentum_5", "momentum_20", "momentum_60", "volatility_20", "sma_gap"]
    if "volume" in prices.columns:
        features.extend(["volume_zscore_20", "volume_ratio_20"])
    labelled = panel.dropna(
        subset=features + ["excess_return", "company_forward_return",
                           "market_forward_return", "outcome_date"]
    ).copy()
    labelled["outcome_date"] = pd.to_datetime(labelled["outcome_date"])
    labelled = labelled.sort_values(["date", "company_code"]).reset_index(drop=True)
    dates = sorted(labelled["date"].dropna().unique())
    if len(dates) < 100:
        raise CompetitionDataError("Not enough feature-complete dates for chronological evaluation.")

    test_dates = dates[max(1, int(len(dates) * 0.75)):]
    # Evaluate weekly (every five sessions) to retain enough out-of-sample
    # cases for a meaningful minimum sample. Calibration still uses only
    # prior out-of-fold forecasts whose complete outcomes matured before the
    # current origin. The resulting cases are time-dependent, so sample count
    # must not be interpreted as an independent-observation count.
    evaluation_dates = test_dates[::5]
    if test_dates and evaluation_dates[-1] != test_dates[-1]:
        evaluation_dates.append(test_dates[-1])
    probabilities, raw_probabilities, outcomes, baselines, outcome_dates, origin_dates = [], [], [], [], [], []
    for test_date in evaluation_dates:
        train = labelled[labelled["outcome_date"] < test_date]
        test = labelled[labelled["date"] == test_date]
        if len(train) < minimum_training_rows or test.empty:
            continue
        if len(train) > maximum_training_rows:
            train = train.tail(maximum_training_rows)
        x_train = train[features].to_numpy(dtype=float)
        y_train = train["label"].to_numpy(dtype=float)
        model = _fit_logistic(x_train, y_train)
        x_test = test[features].to_numpy(dtype=float)
        raw_test_probabilities = _predict(model, x_test)
        # Calibrate only with earlier out-of-fold forecasts whose full outcomes
        # had matured before this test origin. Overlapping 20-session labels are
        # therefore never allowed to leak into the calibration fit.
        matured_history = [
            item for item in zip(raw_probabilities, outcomes, outcome_dates)
            if pd.Timestamp(item[2]) < pd.Timestamp(test_date)
        ]
        calibrator = None
        if len(matured_history) >= 100:
            calibrator = _fit_platt_calibrator(
                np.asarray([item[0] for item in matured_history]),
                np.asarray([item[1] for item in matured_history]),
            )
        calibrated_test_probabilities = (
            _apply_platt_calibrator(calibrator, raw_test_probabilities)
            if calibrator is not None else raw_test_probabilities
        )
        probabilities.extend(calibrated_test_probabilities.tolist())
        raw_probabilities.extend(raw_test_probabilities.tolist())
        outcomes.extend(test["label"].to_numpy(dtype=float).tolist())
        baselines.extend([float(y_train.mean())] * len(test))
        outcome_dates.extend(test["outcome_date"].tolist())
        origin_dates.extend([pd.Timestamp(test_date).date().isoformat()] * len(test))

    if len(probabilities) < 30:
        raise CompetitionDataError(
            "Fewer than 30 matured out-of-sample forecasts are available. "
            "Upload a longer history; do not present a small sample as reliable."
        )

    p = np.asarray(probabilities, dtype=float)
    raw_p = np.asarray(raw_probabilities, dtype=float)
    y = np.asarray(outcomes, dtype=float)
    b = np.asarray(baselines, dtype=float)
    brier = float(np.mean((p - y) ** 2))
    raw_brier = float(np.mean((raw_p - y) ** 2))
    baseline_brier = float(np.mean((b - y) ** 2))
    accuracy = float(np.mean((p >= 0.5) == (y == 1)))
    calibration = []
    for lower in np.arange(0.0, 1.0, 0.2):
        upper = lower + 0.2
        mask = (p >= lower) & ((p < upper) if upper < 1 else (p <= upper))
        if mask.any():
            calibration.append({
                "probability_band": f"{lower:.1f}-{upper:.1f}",
                "mean_probability": float(p[mask].mean()),
                "observed_frequency": float(y[mask].mean()),
                "count": int(mask.sum()),
            })

    latest_date = prices["date"].max()
    latest = panel[panel["date"] == latest_date].dropna(subset=features).copy()
    matured = labelled[labelled["outcome_date"] < latest_date]
    if len(matured) < minimum_training_rows:
        raise CompetitionDataError("Not enough matured labels to create a current forecast.")
    if len(matured) > maximum_training_rows:
        matured = matured.tail(maximum_training_rows)
    final_model = _fit_logistic(
        matured[features].to_numpy(dtype=float),
        matured["label"].to_numpy(dtype=float),
    )
    latest_raw_probabilities = _predict(final_model, latest[features].to_numpy(dtype=float))
    matured_oof = [
        item for item in zip(raw_probabilities, outcomes, outcome_dates)
        if pd.Timestamp(item[2]) < pd.Timestamp(latest_date)
    ]
    final_calibrator = None
    if len(matured_oof) >= 100:
        final_calibrator = _fit_platt_calibrator(
            np.asarray([item[0] for item in matured_oof]),
            np.asarray([item[1] for item in matured_oof]),
        )
    latest["probability_to_outperform_benchmark"] = (
        _apply_platt_calibrator(final_calibrator, latest_raw_probabilities)
        if final_calibrator is not None else latest_raw_probabilities
    )
    latest["forecast_direction"] = np.where(
        latest["probability_to_outperform_benchmark"] >= 0.5,
        "More likely to outperform",
        "More likely to underperform",
    )

    predictions = latest[[
        "company_code", "probability_to_outperform_benchmark", "forecast_direction"
    ]].sort_values("probability_to_outperform_benchmark", ascending=False)
    positive_count = int(np.sum(y == 1))
    negative_count = int(np.sum(y == 0))
    if positive_count and negative_count:
        ordered = np.argsort(p, kind="mergesort")
        sorted_p = p[ordered]
        ranks = np.empty(len(p), dtype=float)
        cursor = 0
        while cursor < len(p):
            end = cursor + 1
            while end < len(p) and sorted_p[end] == sorted_p[cursor]:
                end += 1
            ranks[ordered[cursor:end]] = (cursor + 1 + end) / 2.0
            cursor = end
        auc = float(
            (ranks[y == 1].sum() - positive_count * (positive_count + 1) / 2)
            / (positive_count * negative_count)
        )
    else:
        auc = None
    clipped_p = np.clip(p, 1e-12, 1 - 1e-12)
    log_loss = float(-np.mean(y * np.log(clipped_p) + (1 - y) * np.log(1 - clipped_p)))
    expected_calibration_error = float(sum(
        (item["count"] / len(y)) * abs(item["mean_probability"] - item["observed_frequency"])
        for item in calibration
    )) if calibration else None
    brier_interval = _cluster_bootstrap_brier_interval(p, y, origin_dates)
    benchmark_method = panel.attrs.get(
        "benchmark_method", "Equal-weighted anonymised-company market proxy"
    )
    official_benchmark = benchmark_method == "Organiser-provided benchmark series"
    target_description = (
        "Probability that the anonymised company outperforms the organiser-provided benchmark "
        "over the next 20 trading sessions."
        if official_benchmark else
        "Probability that the anonymised company outperforms the equal-weighted anonymised-company "
        "market proxy over the next 20 trading sessions."
    )
    return {
        "forecast_date": pd.Timestamp(latest_date).date().isoformat(),
        "horizon_sessions": 20,
        "benchmark": benchmark_method,
        "official_benchmark_used": bool(official_benchmark),
        "target_definition": target_description,
        "evaluation_protocol": (
            "Chronological 75% initial training window; evaluation origins every five trading sessions; "
            "20-session outcomes enter training/calibration only after full outcome maturity."
        ),
        "sample_dependence_warning": (
            "20-session outcomes overlap and multiple companies share market dates; test_count is not "
            "an independent-observation count."
        ),
        "brier_score": brier,
        "raw_brier_score": raw_brier,
        "calibration_method": "Matured out-of-fold Platt scaling" if final_calibrator is not None else "Raw logistic probabilities (insufficient matured calibration history)",
        "calibration_sample_count": int(len(matured_oof)),
        "baseline_brier": baseline_brier,
        "brier_skill_score": float(1 - brier / baseline_brier) if baseline_brier > 0 else None,
        "accuracy": accuracy,
        "log_loss": log_loss,
        "roc_auc": auc,
        "expected_calibration_error": expected_calibration_error,
        "brier_cluster_bootstrap_interval": brier_interval,
        "majority_class_accuracy": float(max(y.mean(), 1.0 - y.mean())),
        "test_count": int(len(y)),
        "base_rate": float(y.mean()),
        "calibration_bins": calibration,
        "predictions": predictions.reset_index(drop=True),
        "interpretation": (
            "Probabilities are experimental. Review Brier score, baseline skill, log loss, ROC AUC "
            "and reliability bins together; none guarantees future performance. "
            + ("The organiser-provided benchmark is the target." if official_benchmark
               else "The equal-weighted anonymised-company proxy is not an official index.")
        ),
    }

def rule_based_debate(
    prices: pd.DataFrame,
    company_code: str,
    feed_items: list[dict] | None = None,
) -> dict[str, str]:
    """Provide transparent Bull/Bear/Neutral/Judge roles when no LLM is configured."""
    history = prices[prices["company_code"].astype(str) == str(company_code)].sort_values("date")
    close = pd.to_numeric(history["close"], errors="coerce").dropna()
    if len(close) < 60:
        raise CompetitionDataError("At least 60 observations are required for the role-based debate.")
    momentum_5 = float(close.iloc[-1] / close.iloc[-6] - 1)
    momentum_20 = float(close.iloc[-1] / close.iloc[-21] - 1)
    momentum_60 = float(close.iloc[-1] / close.iloc[-61] - 1)
    volatility = float(close.pct_change().tail(20).std())
    bull = (
        f"Bull agent: 5/20/60-session momentum is {momentum_5:.2%}, "
        f"{momentum_20:.2%}, and {momentum_60:.2%}. "
        "Positive momentum supports a cautious upside hypothesis, not a guarantee."
        if momentum_20 > 0 and momentum_60 > 0 else
        "Bull agent: the supplied price history does not show aligned positive 20- and 60-session momentum."
    )
    bear = (
        f"Bear agent: 20-session volatility is {volatility:.2%}; "
        f"20-session momentum is {momentum_20:.2%}. "
        "Volatility and negative momentum warrant downside-risk review."
        if momentum_20 < 0 or volatility > 0.03 else
        "Bear agent: no strong downside signal appears in the limited price indicators; missing fundamentals remain a risk."
    )
    from signaldesk_guardrails import detect_prompt_injection

    safe_events = []
    for item in (feed_items or [])[:8]:
        if item.get("quarantined", False):
            continue
        event_text = str(item.get("title", "")) + " " + str(item.get("content", ""))
        if not detect_prompt_injection(event_text)["flagged"]:
            safe_events.append(
                f'{str(item.get("event_type", "Feed item"))}: '
                f'{str(item.get("title", ""))[:180]} '
                f'{str(item.get("content", ""))[:240]}'
            )
    event_note = (
        " Unverified live feed context for review (not treated as fact): "
        + " | ".join(safe_events[:3])
        if safe_events else
        " No unverified live feed item was used in this fallback."
    )
    neutral = (
        f"Neutral agent: observable price inputs only. "
        f"5/20/60-session momentum: {momentum_5:.2%}, {momentum_20:.2%}, {momentum_60:.2%}. "
        "No filing, macro, or news conclusion is inferred without primary-source confirmation."
        + event_note
    )
    if (momentum_20 > 0 and momentum_60 > 0) and not (volatility > 0.03):
        conclusion = "Cautiously positive price trend; fundamental and document evidence are still required."
    elif momentum_20 < 0 and momentum_60 < 0:
        conclusion = "Cautiously negative price trend; avoid treating this as a forecast certainty."
    else:
        conclusion = "Inconclusive: signals are mixed or insufficient."
    judge = (
        "Judge agent: compare the Bull, Bear and Neutral cases. "
        f"Decision: {conclusion} "
        + event_note + " This is a deterministic technical debate, not an LLM-generated judgement or investment advice."
    )
    return {"bull": bull, "bear": bear, "neutral": neutral, "judge": judge}

