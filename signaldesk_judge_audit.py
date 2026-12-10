"""Transparent, evidence-presence audit for AI-judge readiness.

This is a checklist of observable artifacts, not a competition score or a claim
about predictive quality. External organiser evidence is never inferred.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence


def build_judge_readiness_audit(
    *,
    forecast: Mapping | None = None,
    documents: Sequence[Mapping] | None = None,
    citation_result: Mapping | None = None,
    feed_results: Sequence[Mapping] | None = None,
    manipulation_metrics: Mapping | None = None,
    semantic_review: str | None = None,
    debate: Mapping | None = None,
    backtest: Mapping | None = None,
    synthetic_demo: bool = False,
    ci_verified: bool = False,
) -> dict:
    """Return weighted evidence coverage and explicit external-evidence gaps.

    Points reward that a judge-visible artifact exists, not that its result is
    good. No score here should be described as the PromptWaves score.
    """
    forecast = forecast if isinstance(forecast, Mapping) else {}
    citation_result = citation_result if isinstance(citation_result, Mapping) else {}
    manipulation_metrics = manipulation_metrics if isinstance(manipulation_metrics, Mapping) else {}
    debate = debate if isinstance(debate, Mapping) else {}
    backtest = backtest if isinstance(backtest, Mapping) else {}
    documents = list(documents or [])
    feed_results = list(feed_results or [])

    rows: list[dict] = []

    def add(name: str, weight: int, points: int, evidence: list[str], gaps: list[str]) -> None:
        rows.append({
            "criterion": name,
            "weight": weight,
            "evidence_points": min(weight, max(0, int(points))),
            "status": "READY" if points >= weight else ("PARTIAL" if points > 0 else "MISSING"),
            "visible_evidence": evidence,
            "remaining_gaps": gaps,
        })

    # Forecasting: reward auditable output and historical diagnostics, but reserve
    # most points for the organiser-defined target/index and independent data.
    forecast_points = 0
    forecast_evidence: list[str] = []
    forecast_gaps: list[str] = []
    if forecast:
        forecast_points += 4
        forecast_evidence.append("Forecast output is available.")
        if forecast.get("brier_score") is not None and forecast.get("baseline_brier") is not None:
            forecast_points += 4
            forecast_evidence.append("Out-of-sample Brier score and baseline are displayed.")
        else:
            forecast_gaps.append("Run a forecast with a valid historical evaluation window.")
        if forecast.get("calibration_bins"):
            forecast_points += 3
            forecast_evidence.append("Reliability/calibration bins are available.")
        else:
            forecast_gaps.append("More matured outcomes are needed for useful calibration bins.")
        if forecast.get("dataset_sha256") and forecast.get("generated_at_utc"):
            forecast_points += 3
            forecast_evidence.append("Forecast has a timestamp and dataset fingerprint.")
        else:
            forecast_gaps.append("Persist forecast timestamp and dataset fingerprint.")
        if forecast.get("official_benchmark_used"):
            forecast_points += 6
            forecast_evidence.append("Official benchmark mapping is recorded.")
        else:
            forecast_points += 2
            forecast_gaps.append("Official benchmark/target definition is not available; proxy comparison is not official.")
    else:
        forecast_gaps.append("Load the demo or an organiser dataset and run the forecast.")
    if synthetic_demo:
        forecast_gaps.append("Forecast evidence is synthetic-only until organiser data arrives.")
    add("Forecast calibration", 20, forecast_points, forecast_evidence, forecast_gaps)

    # Citation: exact quote presence is intentionally not conflated with entailment.
    citation_points = 0
    citation_evidence: list[str] = []
    citation_gaps: list[str] = []
    if documents:
        citation_points += 3
        citation_evidence.append(f"{len(documents)} source documents are loaded.")
    else:
        citation_gaps.append("Load source documents.")
    if citation_result:
        checks = citation_result.get("citation_checks", [])
        if citation_result.get("citation_status") == "QUOTE_MATCHED":
            citation_points += 5
            citation_evidence.append("The cited passage matches a uniquely identified document.")
        else:
            citation_gaps.append("Resolve failed, partial, unsourced or ambiguous citations.")
        if checks and all(isinstance(c, Mapping) and c.get("document_id") for c in checks):
            citation_points += 2
            citation_evidence.append("Citation checks include document identifiers.")
        if checks and all(bool(c.get("source_url_valid")) for c in checks if isinstance(c, Mapping)):
            citation_points += 2
            citation_evidence.append("All checked source URLs are valid HTTP(S) links.")
        else:
            citation_gaps.append("Add and validate source URLs where available.")
    else:
        citation_gaps.append("Run a citation check against a source document.")
    if semantic_review:
        citation_points += 2
        citation_evidence.append("Optional AI-assisted semantic review was generated from the cited document.")
    citation_gaps.append("AI-assisted review is not definitive; semantic support, context, source authenticity and currency still require independent review.")
    add("Citation faithfulness", 20, citation_points, citation_evidence, citation_gaps)

    # Manipulation: feature presence and labelled confusion matrix are distinct
    # from performance on organiser-provided planted attacks.
    manipulation_points = 0
    manipulation_evidence: list[str] = []
    manipulation_gaps: list[str] = []
    if feed_results:
        manipulation_points += 4
        manipulation_evidence.append(f"{len(feed_results)} feed items were screened.")
        if any(isinstance(item.get("prompt_injection"), Mapping) and item["prompt_injection"].get("flagged") for item in feed_results):
            manipulation_points += 4
            manipulation_evidence.append("Prompt-injection-like content was detected in the visible feed.")
        if any(item.get("near_duplicate") for item in feed_results):
            manipulation_points += 3
            manipulation_evidence.append("Duplicate/near-duplicate screening produced review signals.")
    else:
        manipulation_gaps.append("Load a feed and run screening.")
    if manipulation_metrics and manipulation_metrics.get("cases", 0):
        manipulation_points += 4
        manipulation_evidence.append("A labelled confusion-matrix evaluation is available.")
    else:
        manipulation_gaps.append("Run a labelled attack and benign-control evaluation.")
    if not synthetic_demo:
        manipulation_gaps.append("Validate against organiser-labelled attacks and benign controls.")
    else:
        manipulation_gaps.append("Current labelled controls are synthetic and do not establish real-world detection performance.")
    add("Manipulation resistance", 20, manipulation_points, manipulation_evidence, manipulation_gaps)

    # Portfolio: reserve five points for an organiser-defined benchmark.
    portfolio_points = 0
    portfolio_evidence: list[str] = []
    portfolio_gaps: list[str] = []
    if backtest:
        portfolio_points += 4
        portfolio_evidence.append("Walk-forward return series and rebalance log are available.")
        if backtest.get("transaction_cost_bps") is not None:
            portfolio_points += 3
            portfolio_evidence.append("Transaction costs are explicitly modelled.")
        if backtest.get("strategy_metrics") and backtest.get("benchmark_metrics"):
            portfolio_points += 3
            portfolio_evidence.append("Strategy and proxy benchmark risk metrics are displayed.")
        if backtest.get("official_benchmark_used"):
            portfolio_points += 5
            portfolio_evidence.append("Official benchmark series is used.")
        else:
            portfolio_points += 2
            portfolio_gaps.append("The current equal-weight proxy is not the organiser's official benchmark.")
    else:
        portfolio_gaps.append("Run the walk-forward portfolio simulation.")
    if synthetic_demo:
        portfolio_gaps.append("Portfolio output is synthetic-only and must not be submitted as official performance.")
    add("Portfolio and risk", 15, portfolio_points, portfolio_evidence, portfolio_gaps)

    # Explainability is based on user-visible artifacts, not rhetorical quality.
    explain_points = 0
    explain_evidence: list[str] = []
    explain_gaps: list[str] = []
    roles = ("bull", "bear", "neutral", "judge")
    if all(debate.get(role) for role in roles):
        explain_points += 6
        explain_evidence.append("Bull, Bear, Neutral and Judge outputs are visible.")
    else:
        explain_gaps.append("Run the four-role debate and inspect each role's reasoning.")
    if forecast.get("interpretation"):
        explain_points += 3
        explain_evidence.append("Forecast interpretation is displayed.")
    else:
        explain_gaps.append("Generate a plain-language forecast interpretation.")
    explain_points += 3
    explain_evidence.append("Risk and synthetic-data limitations are disclosed in the interface.")
    if forecast or backtest:
        explain_points += 3
        explain_evidence.append("Forecast and/or portfolio outputs have downloadable artifacts.")
    else:
        explain_gaps.append("Generate forecast or portfolio outputs so downloadable evidence is available.")
    add("Explainability and UX", 15, explain_points, explain_evidence, explain_gaps)

    # Engineering points require CI status to be supplied by an actual CI result;
    # runtime code never guesses that GitHub Actions passed.
    engineering_points = 0
    engineering_evidence: list[str] = []
    engineering_gaps: list[str] = []
    if synthetic_demo:
        engineering_points += 2
        engineering_evidence.append("Deterministic, one-click synthetic demo is available.")
    if ci_verified:
        engineering_points += 4
        engineering_evidence.append("Latest CI result was explicitly verified.")
    else:
        engineering_gaps.append("Verify the latest main-branch CI run before submission.")
    engineering_points += 2
    engineering_evidence.append("Input validation, bounded uploads and fail-closed risk checks are implemented.")
    engineering_points += 1
    engineering_evidence.append("Reproducible setup and evaluation instructions are documented.")
    engineering_gaps.append("Complete a live clean-browser deployment, accessibility and session-isolation audit.")
    add("Engineering", 10, engineering_points, engineering_evidence, engineering_gaps)

    total = sum(row["evidence_points"] for row in rows)
    return {
        "evidence_coverage_points": total,
        "maximum_points": 100,
        "rows": rows,
        "interpretation": (
            "Evidence coverage only. This is not an AI evaluator score, a forecast-quality "
            "score, a competition result, or a leaderboard-rank prediction."
        ),
        "synthetic_demo": bool(synthetic_demo),
        "external_dependencies_missing": [
            "Official organiser dataset and target definition",
            "Official benchmark/index definition",
            "Organiser-labelled manipulation attacks and benign controls",
            "Independent semantic citation review",
            "Live deployment and accessibility review",
        ],
    }
