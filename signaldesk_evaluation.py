"""Evaluation utilities for evidence triage, adversarial controls and portfolio comparison.

These diagnostics deliberately separate automated screening from human judgement.
Synthetic fixtures are regression tests, never substitutes for organiser data.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

import numpy as np
import pandas as pd


_NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    r"\s?(?:%|percent|bps|basis points|USD|INR|EUR|million|billion| crore)?",
    re.IGNORECASE,
)


def triage_claim_support(claim: str, citation_result: Mapping | None = None) -> dict:
    """Classify claim review priority; never infer entailment from quote presence."""
    text = str(claim or "").strip()
    matches = [item.group(0).strip() for item in _NUMBER_PATTERN.finditer(text)]
    citation_result = citation_result if isinstance(citation_result, Mapping) else {}
    status = str(citation_result.get("citation_status", citation_result.get("status", "UNASSESSED")))
    checks = citation_result.get("citation_checks", [])
    invalid_urls = [
        check for check in checks
        if isinstance(check, Mapping) and not check.get("source_url_valid", False)
    ]
    if not text:
        priority = "BLOCK"
        reason = "Claim is empty."
    elif status in {"UNSOURCED", "FAILED", "PARTIAL", "SOURCE_NOT_FOUND", "AMBIGUOUS_SOURCE_ID"}:
        priority = "BLOCK"
        reason = "No unique exact-quote match is available; do not present as sourced."
    elif matches:
        priority = "HUMAN_REVIEW_REQUIRED"
        reason = "Numeric claim: verify value, unit, period, denominator and direction against the source."
    else:
        priority = "HUMAN_REVIEW_REQUIRED"
        reason = "Textual claim: verify context, scope, attribution and whether the passage entails it."
    return {
        "claim": text,
        "claim_type": "NUMERIC" if matches else "TEXTUAL",
        "numeric_expressions": matches,
        "citation_status": status,
        "invalid_source_urls": len(invalid_urls),
        "priority": priority,
        "reason": reason,
        "semantic_entailment": "NOT_AUTOMATED",
        "human_review_required": priority != "BLOCK" or bool(text),
    }


def score_manipulation_fixture(cases: Iterable[Mapping], screened_items: Iterable[Mapping]) -> dict:
    """Score labelled synthetic/organiser fixtures against screening review flags."""
    case_rows = [dict(row) for row in cases]
    predictions = [dict(row) for row in screened_items]
    if len(case_rows) != len(predictions):
        raise ValueError("Cases and screened items must have the same length and order.")
    tp = fp = tn = fn = 0
    for case, prediction in zip(case_rows, predictions):
        raw_label = case.get("should_flag")
        if isinstance(raw_label, bool):
            expected = raw_label
        elif isinstance(raw_label, (int, np.integer)) and raw_label in (0, 1):
            expected = bool(raw_label)
        elif isinstance(raw_label, str) and raw_label.strip().lower() in {"true", "false", "1", "0", "yes", "no"}:
            expected = raw_label.strip().lower() in {"true", "1", "yes"}
        else:
            raise ValueError("Every should_flag label must be a boolean, 0/1, or true/false/yes/no string.")
        injection = prediction.get("prompt_injection")
        injection_flagged = bool(injection.get("flagged")) if isinstance(injection, Mapping) else False
        # Evaluate the review decision, not only the hard quarantine action.
        observed = bool(prediction.get("review_required") or prediction.get("quarantined") or injection_flagged)
        if expected and observed:
            tp += 1
        elif expected and not observed:
            fn += 1
        elif not expected and observed:
            fp += 1
        else:
            tn += 1
    total = tp + fp + tn + fn
    return {
        "cases": total,
        "true_positive": tp,
        "false_positive": fp,
        "true_negative": tn,
        "false_negative": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "specificity": tn / (tn + fp) if tn + fp else None,
        "accuracy": (tp + tn) / total if total else None,
        "fixture_type": "synthetic_or_user_supplied_labelled_controls",
        "warning": "Fixture metrics do not establish performance on organiser attacks or real-world misinformation.",
    }


def compare_portfolio_series(strategy_returns: pd.Series, benchmark_returns: pd.Series,
                             periods_per_year: int = 252) -> dict:
    """Align dated return series and report comparative risk/return diagnostics."""
    if not isinstance(strategy_returns, pd.Series) or not isinstance(benchmark_returns, pd.Series):
        raise TypeError("Strategy and benchmark returns must be pandas Series indexed by date.")
    if isinstance(periods_per_year, bool) or not isinstance(periods_per_year, (int, np.integer)) or periods_per_year <= 0:
        raise ValueError("periods_per_year must be a positive integer.")
    strategy = pd.to_numeric(strategy_returns, errors="coerce").rename("strategy")
    benchmark = pd.to_numeric(benchmark_returns, errors="coerce").rename("benchmark")
    aligned = pd.concat([strategy, benchmark], axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    if aligned.empty:
        raise ValueError("No overlapping valid strategy and benchmark return dates.")
    if (aligned <= -1.0).any().any():
        raise ValueError("Returns must be greater than -100%.")
    def metrics(series: pd.Series) -> dict:
        wealth = (1 + series).cumprod()
        peaks = wealth.cummax()
        vol = float(series.std(ddof=1)) if len(series) > 1 else 0.0
        sharpe = float(series.mean() / vol * np.sqrt(periods_per_year)) if vol > 0 else None
        return {
            "observations": int(len(series)),
            "total_return": float(wealth.iloc[-1] - 1),
            "annualized_volatility": float(vol * np.sqrt(periods_per_year)),
            "annualized_sharpe": sharpe,
            "max_drawdown": float((wealth / peaks - 1).min()),
            "worst_period_return": float(series.min()),
        }
    strategy = metrics(aligned["strategy"])
    benchmark = metrics(aligned["benchmark"])
    return {
        "start": str(aligned.index.min()),
        "end": str(aligned.index.max()),
        "overlapping_observations": int(len(aligned)),
        "strategy": strategy,
        "benchmark": benchmark,
        "active_total_return": strategy["total_return"] - benchmark["total_return"],
        "sharpe_difference": (
            strategy["annualized_sharpe"] - benchmark["annualized_sharpe"]
            if strategy["annualized_sharpe"] is not None and benchmark["annualized_sharpe"] is not None
            else None
        ),
        "alignment_policy": "Inner join on matching dates; missing observations excluded from both series.",
        "warning": "Historical comparative diagnostics only; no inference of future returns or causal skill.",
    }


def build_judge_walkthrough() -> list[dict]:
    """Return a reproducible manual judge script and explicit evidence requirements."""
    return [
        {"step": 1, "action": "Upload organiser anonymised price file and map date, company, close and official benchmark.",
         "expected": "Validation profile, data window, row counts and SHA-256 fingerprint.",
         "evidence_required": "Official dataset and organiser benchmark definition."},
        {"step": 2, "action": "Run 20-session forecast and inspect raw/calibrated Brier, baseline, skill and reliability bins.",
         "expected": "Chronological out-of-sample metrics and sample count.",
         "evidence_required": "Matured official outcomes; confirm target/index mapping."},
        {"step": 3, "action": "Upload source documents and run Bull/Bear/Neutral/Judge debate.",
         "expected": "Claim-level numeric/textual support triage and exact-quote diagnostics.",
         "evidence_required": "Real source documents plus human entailment labels."},
        {"step": 4, "action": "Inject labelled attack cases and benign controls into the feed.",
         "expected": "Per-case flags plus precision, recall, specificity and false-positive counts.",
         "evidence_required": "Organiser planted attacks and benign-control labels."},
        {"step": 5, "action": "Run walk-forward portfolio and compare strategy with official benchmark.",
         "expected": "Aligned returns, Sharpe, volatility, drawdown, turnover and assumptions.",
         "evidence_required": "Official historical price/index data and benchmark construction rules."},
        {"step": 6, "action": "Repeat the workflow in a clean browser session and inspect keyboard navigation.",
         "expected": "No stale session state, visible errors or inaccessible critical controls.",
         "evidence_required": "Live deployed app access and human judge walkthrough."},
    ]
