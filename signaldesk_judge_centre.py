"""Judge-facing status dashboard assembled from real session artifacts.

The dashboard reports artifact presence and validation states. It is not a
competition score and never infers that external checks or CI have passed.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from signaldesk_judge_audit import build_judge_readiness_audit


def build_judge_centre_snapshot(
    *,
    profile: Mapping | None = None,
    forecast: Mapping | None = None,
    documents: Sequence[Mapping] | None = None,
    citation_result: object = None,
    feed_results: Sequence[Mapping] | None = None,
    manipulation_metrics: Mapping | None = None,
    semantic_review: str | None = None,
    debate: Mapping | None = None,
    backtest: Mapping | None = None,
    synthetic_demo: bool = False,
) -> dict:
    """Build a transparent summary without treating artifact presence as quality."""
    citation_rows = citation_result if isinstance(citation_result, list) else []
    citation = citation_rows[0] if citation_rows else (
        citation_result if isinstance(citation_result, Mapping) else None
    )
    audit = build_judge_readiness_audit(
        forecast=forecast,
        documents=documents,
        citation_result=citation,
        feed_results=feed_results,
        manipulation_metrics=manipulation_metrics,
        semantic_review=semantic_review,
        debate=debate,
        backtest=backtest,
        synthetic_demo=synthetic_demo,
        ci_verified=False,
    )
    profile = profile if isinstance(profile, Mapping) else {}
    forecast = forecast if isinstance(forecast, Mapping) else {}
    backtest = backtest if isinstance(backtest, Mapping) else {}
    return {
        "dataset": {
            "status": "LOADED" if profile else "MISSING",
            "companies": profile.get("company_count", 0),
            "dates": profile.get("date_count", 0),
            "official_benchmark": bool(profile.get("official_benchmark_used", False)),
        },
        "forecast": {
            "status": "AVAILABLE" if forecast else "MISSING",
            "observations": forecast.get("test_count", 0),
            "brier_score": forecast.get("brier_score"),
            "baseline_brier": forecast.get("baseline_brier"),
        },
        "evidence": {
            "status": "AVAILABLE" if documents and citation else "INCOMPLETE",
            "documents": len(documents or []),
            "citation_result": bool(citation),
        },
        "feed": {
            "status": "SCREENED" if feed_results else "NOT_RUN",
            "items": len(feed_results or []),
        },
        "portfolio": {
            "status": "AVAILABLE" if backtest else "NOT_RUN",
            "official_benchmark": bool(backtest.get("official_benchmark_used", False)),
        },
        "audit": audit,
        "synthetic_demo": bool(synthetic_demo),
        "external_verification": {
            "ci": "VERIFY IN GITHUB ACTIONS",
            "deployment": "NOT VERIFIED IN THIS SESSION",
            "official_dataset": "REQUIRED" if not profile or synthetic_demo else "CONFIRM ORGANISER SOURCE",
        },
    }


def render_judge_command_centre(**artifacts) -> dict:
    """Render a judge-friendly command centre and return its inspectable snapshot."""
    import streamlit as st
    import pandas as pd

    snapshot = build_judge_centre_snapshot(**artifacts)
    st.markdown("### Judge Command Centre")
    st.caption(
        "Live summary of the artifacts currently loaded in this session. "
        "Evidence coverage is not forecast quality or an official competition score."
    )
    if snapshot["synthetic_demo"]:
        st.warning(
            "Synthetic demonstration data is active. These outputs demonstrate workflow "
            "behavior only and are not official competition evidence."
        )
    dataset, forecast, evidence, feed, portfolio = st.columns(5)
    dataset.metric("Dataset", snapshot["dataset"]["status"])
    forecast.metric("Forecast", snapshot["forecast"]["status"])
    evidence.metric("Source evidence", snapshot["evidence"]["status"])
    feed.metric("Feed screening", snapshot["feed"]["status"])
    portfolio.metric("Portfolio", snapshot["portfolio"]["status"])

    detail = st.columns(4)
    detail[0].metric("Companies", snapshot["dataset"]["companies"])
    detail[1].metric("Market dates", snapshot["dataset"]["dates"])
    detail[2].metric("Forecast test cases", snapshot["forecast"]["observations"])
    detail[3].metric("Source documents", snapshot["evidence"]["documents"])

    if snapshot["forecast"]["brier_score"] is not None:
        brier = snapshot["forecast"]["brier_score"]
        baseline = snapshot["forecast"]["baseline_brier"]
        st.write(
            f"**Brier score:** {brier:.4f} · "
            f"**Baseline:** {baseline:.4f}" if baseline is not None
            else f"**Brier score:** {brier:.4f} · Baseline unavailable"
        )
    if not snapshot["dataset"]["official_benchmark"]:
        st.warning("Official organiser benchmark is not confirmed in the loaded dataset.")
    verification = snapshot["external_verification"]
    st.caption(
        "External gates — CI: "
        f"{verification['ci']} · Deployment: {verification['deployment']} · "
        f"Official data: {verification['official_dataset']}"
    )
    audit = snapshot["audit"]
    st.progress(audit["evidence_coverage_points"] / 100)
    st.write(
        f"**Judge-visible evidence coverage: "
        f"{audit['evidence_coverage_points']}/100** — presence checklist only, "
        "not a predicted result."
    )
    table = pd.DataFrame([
        {
            "Area": row["criterion"],
            "Status": row["status"],
            "Evidence": f"{row['evidence_points']}/{row['weight']}",
            "Next gap": "; ".join(row["remaining_gaps"][:2]) or "No listed gap",
        }
        for row in audit["rows"]
    ])
    st.dataframe(table, use_container_width=True, hide_index=True)
    return snapshot
