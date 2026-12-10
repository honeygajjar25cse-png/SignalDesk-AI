"""Reproducible official-data benchmark runner for SignalDesk forecasts.

Requires an organiser-issued anonymised price file and its official benchmark
series. This tool refuses to score against the internal equal-weighted proxy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from signaldesk_competition import (
    CompetitionDataError, evaluate_and_forecast, prepare_anonymised_prices,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", required=True, type=Path, help="Original organiser anonymised price CSV")
    parser.add_argument("--date", required=True, help="Exact date-column name")
    parser.add_argument("--company", required=True, help="Exact anonymised company-code column name")
    parser.add_argument("--close", required=True, help="Exact positive closing-price column name")
    parser.add_argument("--benchmark", required=True, help="Exact organiser benchmark close column name")
    parser.add_argument("--volume", help="Optional volume column")
    parser.add_argument("--sector", help="Optional sector column")
    parser.add_argument("--output", type=Path, default=Path("official_benchmark_report.json"))
    args = parser.parse_args()

    if not args.prices.is_file():
        parser.error(f"Price file does not exist: {args.prices}")
    if args.prices.stat().st_size > 20 * 1024 * 1024:
        parser.error("Price file exceeds the application's 20 MB upload limit.")
    original_hash = sha256(args.prices)
    try:
        raw = pd.read_csv(args.prices, low_memory=False)
        clean, profile = prepare_anonymised_prices(
            raw, args.date, args.company, args.close,
            args.volume, args.sector, args.benchmark,
        )
        if not profile["official_benchmark_used"]:
            raise CompetitionDataError("Official benchmark series is missing; proxy scoring is prohibited.")
        result = evaluate_and_forecast(clean)
        if not result.get("official_benchmark_used"):
            raise CompetitionDataError("Forecast engine did not use the organiser benchmark.")
    except (CompetitionDataError, ValueError, KeyError, pd.errors.ParserError) as error:
        parser.error(str(error))

    predictions = result.pop("predictions")
    report = {
        "report_type": "official_benchmark_candidate_run",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "filename": args.prices.name,
            "sha256": original_hash,
            "bytes": args.prices.stat().st_size,
            "profile": profile,
        },
        "configuration": {
            "date_column": args.date, "company_column": args.company,
            "close_column": args.close, "benchmark_column": args.benchmark,
            "volume_column": args.volume, "sector_column": args.sector,
            "horizon_sessions": 20,
        },
        "forecast_evaluation": result,
        "latest_predictions": predictions.to_dict(orient="records"),
        "limitations": [
            "This is a reproducible local evaluation, not an organiser-certified score.",
            "Confirm the organiser's exact target, cutoff, benchmark construction and missing-data rules.",
            "Overlapping 20-session outcomes are dependent; test_count is not an independent sample size.",
            "Do not use this run if the supplied file includes sealed future labels unavailable at the permitted forecast cutoff.",
        ],
    }
    args.output.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "dataset_sha256": original_hash,
        "official_benchmark_used": result["official_benchmark_used"],
        "test_count": result["test_count"],
        "brier_score": result["brier_score"],
        "baseline_brier": result["baseline_brier"],
        "brier_skill_score": result["brier_skill_score"],
        "log_loss": result["log_loss"],
        "roc_auc": result["roc_auc"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
