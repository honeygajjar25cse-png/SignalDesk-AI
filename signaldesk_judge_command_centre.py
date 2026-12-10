"""Judge-facing overview of evidence readiness and outstanding validation gaps.

The displayed points measure presence of reviewable artifacts only. They are not
forecast accuracy, an organiser score, or a prediction of leaderboard position.
"""
from __future__ import annotations

import streamlit as st

from signaldesk_judge_audit import build_judge_readiness_audit


def render_judge_command_centre() -> dict:
    """Render a live summary from the current Competition Desk session."""
    forecast = st.session_state.get("competition_forecast")
    documents = st.session_state.get("competition_documents") or []
    citations = st.session_state.get("competition_citation_result") or {}
    feed = (
        st.session_state.get("competition_screened_feed")
        or st.session_state.get("competition_feed_items")
        or []
    )
    manipulation = st.session_state.get("competition_manipulation_metrics") or {}
    semantic_review = st.session_state.get("competition_semantic_review")
    debate = st.session_state.get("competition_debate") or {}
    backtest = st.session_state.get("competition_walk_forward") or {}
    synthetic = bool(st.session_state.get("competition_demo_mode"))

    audit = build_judge_readiness_audit(
        forecast=forecast,
        documents=documents,
        citation_result=citations,
        feed_results=feed,
        manipulation_metrics=manipulation,
        semantic_review=semantic_review,
        debate=debate,
        backtest=backtest,
        synthetic_demo=synthetic,
        ci_verified=False,
    )

    st.markdown("### Judge Command Centre")
    st.caption(
        "Live checklist of evidence currently available in this session. "
        "It measures evidence coverage, not the official competition score."
    )
    if synthetic:
        st.warning(
            "Synthetic demo data is active. Use it to demonstrate the workflow only; "
            "these results are not official dataset performance."
        )

    score_col, forecast_col, evidence_col, mode_col = st.columns(4)
    score_col.metric(
        "Evidence coverage",
        f'{audit["evidence_coverage_points"]}/{audit["maximum_points"]}',
    )
    score_col.caption("Artifact completeness only")
    forecast_col.metric("Forecast", "Available" if forecast else "Not run")
    evidence_col.metric("Source documents", len(documents))
    mode_col.metric("Dataset mode", "Synthetic" if synthetic else (
        "Organiser upload" if st.session_state.get("competition_prices") is not None
        else "Waiting for data"
    ))

    rows = [
        {
            "Area": row["criterion"],
            "Status": row["status"],
            "Evidence": f'{row["evidence_points"]}/{row["weight"]}',
            "What is still needed": " ".join(row["remaining_gaps"]) or "No checklist gap recorded",
        }
        for row in audit["rows"]
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)

    gaps = [
        gap
        for row in audit["rows"]
        for gap in row["remaining_gaps"]
    ]
    with st.expander(f"Open judge review notes ({len(gaps)} items)", expanded=bool(gaps)):
        if gaps:
            for gap in dict.fromkeys(gaps):
                st.markdown(f"- {gap}")
        else:
            st.success("No evidence-presence gaps are currently recorded.")
        st.caption(audit["interpretation"])
    st.caption(
        "CI status is intentionally not inferred by the running app. "
        "Verify the latest GitHub Actions run separately before submission."
    )
    return audit
