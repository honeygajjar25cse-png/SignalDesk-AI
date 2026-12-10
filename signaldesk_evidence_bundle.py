"""Portable, privacy-conscious judge evidence bundle builder.

The bundle contains generated evaluation artifacts and provenance metadata only.
It deliberately excludes uploaded source-document bodies, credentials and secrets.
"""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Any, Mapping

import pandas as pd


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, indent=2, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


def build_judge_evidence_bundle(
    *,
    readiness_audit: Mapping[str, Any],
    synthetic_demo: bool,
    dataset_sha256: str | None = None,
    forecast: Mapping[str, Any] | None = None,
    debate: Mapping[str, Any] | None = None,
    citation_result: Any = None,
    manipulation_metrics: Mapping[str, Any] | None = None,
    backtest: Mapping[str, Any] | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Create a ZIP of reproducible outputs without exporting raw source documents."""
    if not isinstance(readiness_audit, Mapping):
        raise TypeError("readiness_audit must be a mapping.")
    if dataset_sha256 and (
        len(str(dataset_sha256)) != 64
        or any(char not in "0123456789abcdefABCDEF" for char in str(dataset_sha256))
    ):
        raise ValueError("dataset_sha256 must be a 64-character hexadecimal SHA-256 digest.")

    files: dict[str, bytes] = {"judge_readiness_audit.json": _json_bytes(dict(readiness_audit))}
    if isinstance(forecast, Mapping) and forecast:
        forecast_payload = dict(forecast)
        predictions = forecast_payload.pop("predictions", None)
        files["forecast/forecast_commitment.json"] = _json_bytes(forecast_payload)
        if isinstance(predictions, pd.DataFrame):
            files["forecast/predictions.csv"] = predictions.to_csv(index=False).encode("utf-8")
        elif isinstance(predictions, list):
            files["forecast/predictions.csv"] = pd.DataFrame(predictions).to_csv(index=False).encode("utf-8")
    if isinstance(debate, Mapping) and debate:
        files["research/agent_debate.json"] = _json_bytes(dict(debate))
    if citation_result is not None:
        files["evidence/citation_checks.json"] = _json_bytes(citation_result)
    if isinstance(manipulation_metrics, Mapping) and manipulation_metrics:
        files["manipulation/labelled_screening_metrics.json"] = _json_bytes(dict(manipulation_metrics))
    if isinstance(backtest, Mapping) and backtest:
        summary = {key: value for key, value in backtest.items()
                   if not isinstance(value, (pd.DataFrame, pd.Series))}
        files["portfolio/backtest_summary.json"] = _json_bytes(summary)
        returns, benchmark = backtest.get("strategy_returns"), backtest.get("benchmark_returns")
        if isinstance(returns, pd.Series) and isinstance(benchmark, pd.Series):
            aligned = pd.concat([returns.rename("strategy_return"), benchmark.rename("benchmark_return")], axis=1)
            aligned.index.name = "date"
            files["portfolio/backtest_returns.csv"] = aligned.reset_index().to_csv(index=False).encode("utf-8")
        rebalance_log = backtest.get("rebalance_log")
        if isinstance(rebalance_log, pd.DataFrame):
            files["portfolio/rebalance_log.csv"] = rebalance_log.to_csv(index=False).encode("utf-8")

    manifest = {
        "bundle_schema_version": "1.0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "synthetic_demo": bool(synthetic_demo),
        "dataset_sha256": dataset_sha256,
        "included_files": sorted(files),
        "privacy": {
            "raw_uploaded_source_documents_included": False,
            "credentials_or_api_keys_included": False,
            "note": "Only generated outputs and audit metadata are included. Review exported files before sharing.",
        },
        "limitations": [
            "Synthetic-demo outputs are demonstration fixtures, not organiser evaluation evidence.",
            "A readiness audit measures evidence presence, not forecast quality or competition score.",
            "Historical portfolio simulations do not establish future performance.",
        ],
    }
    files["manifest.json"] = _json_bytes(manifest)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, payload in sorted(files.items()):
            archive.writestr(path, payload)
    return buffer.getvalue(), manifest
