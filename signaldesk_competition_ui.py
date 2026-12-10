"""Streamlit UI for the competition-safe SignalDesk research desk."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

import pandas as pd
import altair as alt
import streamlit as st

from signaldesk_ai import (
    AIProviderError, is_ai_configured, run_multi_agent_debate,
    review_claim_entailment,
)
from signaldesk_competition import (
    CompetitionDataError, infer_price_columns, prepare_anonymised_prices,
    evaluate_and_forecast, rule_based_debate,
)
from signaldesk_guardrails import (
    detect_prompt_injection, verify_citations, screen_feed_items,
    audit_agent_citations,
)
from signaldesk_evaluation import (
    build_judge_walkthrough, compare_portfolio_series,
    score_manipulation_fixture, triage_claim_support,
)
from signaldesk_judge_audit import build_judge_readiness_audit
from signaldesk_judge_command_centre import render_judge_command_centre
from signaldesk_validation import audit_time_series, validate_chronological_split
from signaldesk_judge_centre import render_judge_command_centre
from signaldesk_evidence_bundle import build_judge_evidence_bundle
from signaldesk_portfolio import (
    assess_trade, portfolio_performance, stress_test,
    walk_forward_momentum_backtest,
)

from tools.synthetic_test_data import (
    SYNTHETIC_NOTICE, make_synthetic_prices,
    make_synthetic_documents, make_synthetic_feed,
)


def render_competition_desk():


    render_judge_command_centre()

    st.markdown("## SignalDesk AI — Competition Research Desk")
    st.caption("Point-in-time research using only the anonymised dataset supplied by the organisers.")

    render_judge_command_centre(
        profile=st.session_state.get("competition_profile"),
        forecast=st.session_state.get("competition_forecast"),
        documents=st.session_state.get("competition_documents", []),
        citation_result=st.session_state.get("competition_citation_result"),
        feed_results=st.session_state.get("competition_screened_feed", []),
        manipulation_metrics=st.session_state.get("competition_manipulation_metrics"),
        semantic_review=st.session_state.get("competition_semantic_review"),
        debate=st.session_state.get("competition_debate"),
        backtest=st.session_state.get("competition_walk_forward"),
        synthetic_demo=bool(st.session_state.get("competition_demo_mode")),
    )

    demo_col, clear_col = st.columns([2, 1])
    if demo_col.button("Load interactive synthetic judge demo", key="load_synthetic_judge_demo", use_container_width=True):
        raw_demo = make_synthetic_prices()
        clean_demo, demo_profile = prepare_anonymised_prices(
            raw_demo, "date", "company_code", "close", "volume", "sector"
        )
        demo_bytes = raw_demo.to_csv(index=False).encode("utf-8")
        st.session_state["competition_prices"] = clean_demo
        st.session_state["competition_profile"] = demo_profile
        demo_fingerprint = hashlib.sha256(demo_bytes).hexdigest()
        st.session_state["competition_price_fingerprint"] = demo_fingerprint
        st.session_state["competition_demo_mode"] = True
        demo_forecast = evaluate_and_forecast(clean_demo)
        demo_forecast["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
        demo_forecast["dataset_sha256"] = demo_fingerprint
        demo_forecast["model_version"] = "signaldesk-relative-performance-v2-calibrated"
        demo_forecast["official_benchmark_used"] = False
        st.session_state["competition_forecast"] = demo_forecast
        demo_backtest = walk_forward_momentum_backtest(
            clean_demo, lookback_sessions=20, rebalance_every=20,
            top_n=10, max_weight=0.10, transaction_cost_bps=10.0,
        )
        demo_backtest["official_benchmark_used"] = False
        st.session_state["competition_walk_forward"] = demo_backtest
        demo_documents = make_synthetic_documents().fillna("").to_dict("records")
        st.session_state["competition_documents"] = demo_documents
        st.session_state["competition_documents_fingerprint"] = "synthetic-demo-documents-v1"
        demo_claim = "SIM-001 reported a fictional revenue increase of 8 percent."
        st.session_state["competition_citation_result"] = verify_citations(
            [{"claim_id": "synthetic-demo-claim", "claim": demo_claim,
              "citations": [{"document_id": "SYN-DOC-001",
                             "passage": "SIM-001 reported a fictional revenue increase of 8 percent."}]}],
            demo_documents,
        )
        st.session_state["competition_citation_claim_text"] = demo_claim
        demo_feed = make_synthetic_feed().rename(columns={"published_at": "timestamp"})
        st.session_state["competition_feed_items"] = demo_feed.fillna("").to_dict("records")
        demo_screened_feed = screen_feed_items(st.session_state["competition_feed_items"])
        demo_safe_headlines = [
            item for item in demo_screened_feed if not item.get("quarantined", False)
        ]
        st.session_state["competition_debate"] = rule_based_debate(
            clean_demo, "SIM-001", demo_safe_headlines
        )
        st.session_state["competition_debate_mode"] = "Deterministic offline fallback"
        st.session_state.pop("competition_feed_fingerprint", None)
        st.session_state.pop("competition_screened_feed_fingerprint", None)
        st.session_state.pop("competition_semantic_review", None)
        st.session_state.pop("competition_manipulation_metrics", None)
        st.session_state.pop("competition_walk_forward_error", None)
        st.session_state["competition_paper_positions"] = {}
        st.session_state["competition_paper_cash"] = 1000000.0
        st.rerun()
    if clear_col.button("Clear demo", key="clear_synthetic_judge_demo", use_container_width=True):
        for demo_key in (
            "competition_demo_mode", "competition_prices", "competition_profile",
            "competition_price_fingerprint", "competition_documents",
            "competition_documents_fingerprint", "competition_citation_result",
            "competition_citation_claim_text", "competition_feed_items",
            "competition_feed_fingerprint", "competition_screened_feed",
            "competition_screened_feed_fingerprint", "competition_forecast",
            "competition_debate", "competition_debate_mode",
            "competition_walk_forward", "competition_manipulation_metrics",
            "competition_semantic_review", "competition_forecast_error",
            "competition_walk_forward_error",
        ):
            st.session_state.pop(demo_key, None)
        st.session_state["competition_paper_positions"] = {}
        st.session_state["competition_paper_cash"] = 1000000.0
        st.rerun()
    if st.session_state.get("competition_demo_mode"):
        st.warning(
            SYNTHETIC_NOTICE + " Use this mode to demonstrate the workflow only. "
            "Never submit these generated results as PromptWaves evaluation evidence."
        )
    st.warning(
        "This Competition Desk uses only the uploaded anonymised dataset and does not call "
        "external market-data or public-news providers. A dedicated competition-only deployment "
        "can disable the separate Research Desk workspaces. Do not upload real company identities "
        "or shifted-date mappings."
    )
    st.info(
        "Upload the organiser's anonymised price CSV. The app will not guess identities, "
        "fetch external prices, or treat a headline as verified evidence."
    )

    price_file = st.file_uploader(
        "Official anonymised price dataset (CSV)",
        type=["csv"], key="competition_price_upload",
        help="Use only the file supplied by PromptWaves. Maximum accepted size: 20 MB."
    )
    if price_file is None and not st.session_state.get("competition_demo_mode"):
        st.session_state.pop("competition_prices", None)
        st.session_state.pop("competition_profile", None)
        st.session_state.pop("competition_forecast", None)
        st.session_state.pop("competition_forecast_error", None)
        st.session_state.pop("competition_price_fingerprint", None)
    if price_file is not None:
        if st.session_state.get("competition_demo_mode"):
            for demo_key in (
                "competition_documents", "competition_documents_fingerprint",
                "competition_feed_items", "competition_feed_fingerprint",
                "competition_screened_feed", "competition_screened_feed_fingerprint",
                "competition_citation_result", "competition_citation_claim_text",
                "competition_semantic_review", "competition_manipulation_metrics",
                "competition_debate", "competition_debate_mode",
            ):
                st.session_state.pop(demo_key, None)
        st.session_state["competition_demo_mode"] = False
        fingerprint = hashlib.sha256(price_file.getvalue()).hexdigest()
        if st.session_state.get("competition_price_fingerprint") != fingerprint:
            st.session_state.pop("competition_prices", None)
            st.session_state.pop("competition_profile", None)
            st.session_state.pop("competition_forecast", None)
            st.session_state.pop("competition_forecast_error", None)
            st.session_state.pop("competition_debate", None)
            st.session_state["competition_paper_positions"] = {}
            st.session_state["competition_paper_cash"] = 1000000.0
            st.session_state["competition_price_fingerprint"] = fingerprint
        if price_file.size > 20 * 1024 * 1024:
            st.error("File exceeds the 20 MB safety limit. Use the official smaller export.")
        else:
            try:
                price_frame = pd.read_csv(price_file, low_memory=False)
                if price_frame.empty or price_frame.shape[1] < 3:
                    raise CompetitionDataError("The CSV must contain at least three columns and one data row.")
                suggested = infer_price_columns(price_frame.columns)
                columns = list(price_frame.columns)
                with st.form("competition_price_mapping"):
                    st.subheader("Confirm the anonymised price schema")
                    date_col = st.selectbox("Date column", columns, index=columns.index(suggested["date"]) if suggested["date"] in columns else 0)
                    company_col = st.selectbox("Anonymised company-code column", columns, index=columns.index(suggested["company"]) if suggested["company"] in columns else min(1, len(columns)-1))
                    close_col = st.selectbox("Closing-price column", columns, index=columns.index(suggested["close"]) if suggested["close"] in columns else min(2, len(columns)-1))
                    optional_columns = ["(Not included)"] + columns
                    volume_default = optional_columns.index(suggested["volume"]) if suggested["volume"] in optional_columns else 0
                    sector_default = optional_columns.index(suggested["sector"]) if suggested["sector"] in optional_columns else 0
                    volume_choice = st.selectbox("Volume column (optional)", optional_columns, index=volume_default)
                    sector_choice = st.selectbox("Sector column (optional)", optional_columns, index=sector_default)
                    benchmark_default = optional_columns.index(suggested["benchmark"]) if suggested["benchmark"] in optional_columns else 0
                    benchmark_choice = st.selectbox("Official benchmark close column (optional)", optional_columns, index=benchmark_default)
                    load_prices = st.form_submit_button("Validate organiser dataset", use_container_width=True)
                if load_prices:
                    clean_prices, profile = prepare_anonymised_prices(
                        price_frame, date_col, company_col, close_col,
                        None if volume_choice == "(Not included)" else volume_choice,
                        None if sector_choice == "(Not included)" else sector_choice,
                        None if benchmark_choice == "(Not included)" else benchmark_choice,
                    )
                    st.session_state["competition_prices"] = clean_prices
                    st.session_state["competition_profile"] = profile
                    st.session_state.pop("competition_forecast", None)
                    st.success("Dataset passed structural validation. No external market source was used.")
            except (UnicodeDecodeError, pd.errors.ParserError, CompetitionDataError, ValueError) as error:
                st.error(f"Dataset validation failed: {error}")
            except Exception:
                st.error("The uploaded CSV could not be processed. Check the file encoding and column structure.")

    prices = st.session_state.get("competition_prices")
    if prices is not None:
        profile = st.session_state["competition_profile"]
        st.subheader("Independent data and chronology checks")
        try:
            quality_audit = audit_time_series(
                prices, date_column="date", value_column="close",
                entity_column="company_code",
            )
            unique_dates = pd.Series(pd.to_datetime(prices["date"], errors="coerce").dropna().sort_values().unique())
            split_at = max(1, int(len(unique_dates) * 0.8))
            if split_at < len(unique_dates):
                chronology_audit = validate_chronological_split(
                    unique_dates.iloc[:split_at], unique_dates.iloc[split_at:]
                )
            else:
                chronology_audit = {"status": "REVIEW_REQUIRED", "reason": "Not enough unique dates for a chronological holdout."}
            v1, v2, v3 = st.columns(3)
            v1.metric("Structural quality", quality_audit["status"])
            v2.metric("Chronological holdout", chronology_audit["status"])
            v3.metric("Duplicate observation rows", quality_audit["duplicate_key_rows"])
            if quality_audit["issues"]:
                for issue in quality_audit["issues"]:
                    st.warning(issue)
            else:
                st.success("No structural date/value/duplicate issues detected by the independent audit.")
            st.caption(quality_audit["warning"])
            st.caption(chronology_audit["reason"])
        except (KeyError, TypeError, ValueError) as error:
            st.warning(f"Independent validation could not complete: {error}")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Anonymised companies", profile["company_count"])
        m2.metric("Market dates", profile["date_count"])
        m3.metric("Valid price rows", f'{profile["valid_rows"]:,}')
        m4.metric("Rows removed", f'{profile["input_rows"] - profile["valid_rows"]:,}')
        st.caption(
            f'Dataset window: {profile["first_date"]} to {profile["last_date"]}. '
            f'Benchmark: {profile["benchmark_method"]}.'
        )
        st.caption(
            f'Volume features: {"enabled" if profile["volume_used"] else "not available"} · '
            f'Sector metadata: {"enabled" if profile["sector_used"] else "not available"}'
        )
        if not profile["official_benchmark_used"]:
            st.warning(
                "No organiser benchmark column was mapped. Forecasts currently use an equal-weighted anonymised-company proxy; "
                "do not describe this as the official index."
            )
        if profile["sector_conflicting_companies"]:
            st.warning(
                f'{profile["sector_conflicting_companies"]} anonymised company codes have conflicting sector labels. '
                "The paper-portfolio sector gate uses the most frequent label; verify the organiser data before trading."
            )
        st.dataframe(prices.head(12), use_container_width=True, hide_index=True)

        if st.button("Run 4-week relative-performance forecast", type="primary", use_container_width=True):
            try:
                st.session_state.pop("competition_forecast", None)
                with st.spinner("Running chronological, outcome-maturity-aware evaluation..."):
                    forecast_record = evaluate_and_forecast(prices)
                    forecast_record["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
                    forecast_record["dataset_sha256"] = st.session_state.get("competition_price_fingerprint")
                    forecast_record["model_version"] = "signaldesk-relative-performance-v2-calibrated"
                    forecast_record["official_benchmark_used"] = bool(
                        st.session_state.get("competition_profile", {}).get("official_benchmark_used", False)
                    )
                    st.session_state["competition_forecast"] = forecast_record
                st.session_state["competition_forecast_error"] = None
            except CompetitionDataError as error:
                st.session_state["competition_forecast_error"] = str(error)
        if st.session_state.get("competition_forecast_error"):
            st.error(st.session_state["competition_forecast_error"])

        result = st.session_state.get("competition_forecast")
        if result:
            st.subheader("Forecast calibration and out-of-sample results")
            a, b, c, d = st.columns(4)
            a.metric("Brier score", f'{result["brier_score"]:.4f}', help="Lower is better; 0 is perfect. Uses leakage-safe calibrated probabilities where sufficient history exists.")
            b.metric("Raw Brier", f'{result.get("raw_brier_score", result["brier_score"]):.4f}')
            c.metric("Baseline Brier", f'{result["baseline_brier"]:.4f}')
            d.metric("Out-of-sample cases", f'{result["test_count"]:,}')
            q1, q2, q3 = st.columns(3)
            q1.metric("Log loss", f'{result.get("log_loss", float("nan")):.4f}')
            q2.metric("ROC AUC", "N/A" if result.get("roc_auc") is None else f'{result["roc_auc"]:.3f}')
            q3.metric("Expected calibration error", "N/A" if result.get("expected_calibration_error") is None else f'{result["expected_calibration_error"]:.3f}')
            brier_interval = result.get("brier_cluster_bootstrap_interval")
            if brier_interval:
                st.caption(
                    f'95% forecast-origin cluster-bootstrap Brier interval: '
                    f'{brier_interval["lower"]:.4f}–{brier_interval["upper"]:.4f} '
                    f'({brier_interval["forecast_origin_clusters"]} date clusters). '
                    f'{brier_interval["warning"]}'
                )
            else:
                st.caption("A cluster-bootstrap Brier interval needs at least 10 forecast-origin dates.")
            st.caption(
                f'Probability calibration: {result.get("calibration_method", "Not reported")} · '
                f'Matured historical calibration cases: {result.get("calibration_sample_count", 0):,}'
            )
            if result.get("raw_brier_score") is not None:
                skill_value = result["brier_skill_score"]
                skill_text = "N/A" if skill_value is None else f"{skill_value:.2%}"
                st.caption(
                    f"Brier skill vs expanding base-rate baseline: {skill_text}. "
                    "Calibration is fitted only from prior out-of-fold forecasts whose full 20-session outcomes had matured."
                )
            if result["brier_score"] < result["baseline_brier"]:
                st.success("The model beat the historical base-rate benchmark on this evaluation window.")
            else:
                st.warning("The model did not beat the base-rate benchmark. Do not present it as a validated edge.")
            st.write(f'**Forecast date:** {result["forecast_date"]} · **Horizon:** 20 trading sessions')
            st.write(f"**Target:** {result.get('target_definition', 'Outperformance over the selected benchmark over 20 trading sessions.')}")
            st.caption(result.get("evaluation_protocol", "Chronological out-of-sample evaluation."))
            st.caption(result.get("sample_dependence_warning", "Test cases may be dependent; do not interpret them as independent observations."))
            st.caption(result["interpretation"])
            st.info(
                "How to read this: lower Brier is better. Brier skill above zero means "
                "the model beat the historical base-rate forecast on this test window. "
                "The reliability table compares predicted probabilities with observed frequencies; "
                "a small sample or uneven bins can make calibration uncertain."
            )
            st.caption(
                f'Forecast generated: {result.get("generated_at_utc", "timestamp unavailable")} · '
                f'Model: {result.get("model_version", "unknown")} · '
                f'Dataset SHA-256: {str(result.get("dataset_sha256", ""))[:16]}…'
            )
            st.subheader("Company-level forecast probabilities")
            st.dataframe(result["predictions"], use_container_width=True, hide_index=True)
            st.subheader("Reliability / calibration table")
            if result["calibration_bins"]:
                st.dataframe(pd.DataFrame(result["calibration_bins"]), use_container_width=True, hide_index=True)
            else:
                st.info("Not enough forecasts per probability band to assess calibration.")
            st.download_button(
                "Download forecast outputs",
                data=result["predictions"].to_csv(index=False).encode("utf-8"),
                file_name="signaldesk_competition_forecasts.csv",
                mime="text/csv",
            )
            forecast_json = {
                key: value for key, value in result.items() if key != "predictions"
            }
            forecast_json["predictions"] = result["predictions"].to_dict(orient="records")
            st.download_button(
                "Download timestamped forecast commitment (JSON)",
                data=json.dumps(forecast_json, indent=2, default=str).encode("utf-8"),
                file_name="signaldesk_forecast_commitment.json",
                mime="application/json",
            )
            st.caption("The benchmark series selected above is used for the forecast target. Confirm it matches the organiser's exact index definition before final scoring.")

    st.divider()
    st.subheader("Evidence and citation integrity")
    st.caption("Upload the organiser's source-document export with document_id, title, content and optional company_code/source fields.")
    document_file = st.file_uploader("Source documents CSV (optional)", type=["csv"], key="competition_documents_upload")
    if document_file is None and not st.session_state.get("competition_demo_mode"):
        st.session_state.pop("competition_documents", None)
        st.session_state.pop("competition_citation_result", None)
        st.session_state.pop("competition_citation_claim_text", None)
        st.session_state.pop("competition_semantic_review", None)
        st.session_state.pop("competition_documents_fingerprint", None)
    if document_file is not None:
        document_fingerprint = hashlib.sha256(document_file.getvalue()).hexdigest()
        if st.session_state.get("competition_documents_fingerprint") != document_fingerprint:
            st.session_state.pop("competition_documents", None)
            st.session_state.pop("competition_citation_result", None)
            st.session_state.pop("competition_semantic_review", None)
            st.session_state["competition_documents_fingerprint"] = document_fingerprint
        if document_file.size > 20 * 1024 * 1024:
            st.error("Document file exceeds the 20 MB safety limit.")
        else:
            try:
                docs_frame = pd.read_csv(document_file, low_memory=False)
                required_docs = {"document_id", "title", "content"}
                if not required_docs.issubset(docs_frame.columns):
                    st.error("Document CSV must contain document_id, title and content columns. Map/rename columns in a copy first.")
                else:
                    st.session_state["competition_documents"] = docs_frame.fillna("").to_dict("records")
                    st.success(f'Loaded {len(docs_frame):,} source documents for local citation checks.')
            except Exception:
                st.error("Could not read the document CSV.")
    documents = st.session_state.get("competition_documents", [])
    if documents:
        with st.form("competition_claim_form"):
            feed_titles = ["Manual claim"] + [
                str(item.get("title", "")) for item in st.session_state.get("competition_feed_items", [])
                if str(item.get("title", "")).strip()
            ]
            selected_feed_claim = st.selectbox("Feed claim to verify first", feed_titles)
            claim_text = st.text_area(
                "Research claim to audit",
                value="" if selected_feed_claim == "Manual claim" else selected_feed_claim,
                help="For a false fraud claim or rumour, select it above and check it against a supplied primary-source passage before treating it as factual."
            )
            doc_ids = [str(doc.get("document_id", "")) for doc in documents]
            chosen_doc = st.selectbox("Source document", doc_ids)
            excerpt = st.text_area("Exact source passage")
            save_claim = st.form_submit_button("Check citation integrity")
        if save_claim:
            citation_results = verify_citations(
                [{"claim_id": "manual-claim", "claim": claim_text,
                  "citations": [{"document_id": chosen_doc, "passage": excerpt}]}],
                documents,
            )
            st.session_state["competition_citation_result"] = citation_results
            st.session_state["competition_citation_claim_text"] = claim_text.strip()
            st.session_state.pop("competition_semantic_review", None)
        if st.session_state.get("competition_citation_result"):
            citation_result = st.session_state["competition_citation_result"][0]
            st.metric("Citation status", citation_result["citation_status"])
            st.caption(citation_result.get("note", "Quote matching is not semantic verification."))
            if citation_result.get("citation_checks"):
                st.dataframe(
                    pd.DataFrame(citation_result["citation_checks"]),
                    use_container_width=True,
                    hide_index=True,
                )
            triage = triage_claim_support(
                st.session_state.get("competition_citation_claim_text", ""),
                citation_result,
            )
            st.markdown("**Claim support triage**")
            t1, t2, t3 = st.columns(3)
            t1.metric("Claim type", triage["claim_type"])
            t2.metric("Review priority", triage["priority"])
            t3.metric("Invalid source URLs", triage["invalid_source_urls"])
            if triage["numeric_expressions"]:
                st.write("Numeric expressions detected:", ", ".join(triage["numeric_expressions"]))
            st.caption(triage["reason"] + " Semantic entailment remains a human-review task.")
            if is_ai_configured():
                if st.button("Run AI-assisted semantic support review", key="run_ai_semantic_review"):
                    with st.spinner("Comparing the claim with the supplied source passage..."):
                        try:
                            cited_ids = {
                                str(check.get("document_id", "")).strip()
                                for check in citation_result.get("citation_checks", [])
                                if check.get("quote_status") == "QUOTE_MATCHED"
                            }
                            cited_documents = [
                                document for document in documents
                                if str(document.get("document_id", "")).strip() in cited_ids
                            ]
                            st.session_state["competition_semantic_review"] = review_claim_entailment(
                                st.session_state.get("competition_citation_claim_text", ""),
                                cited_documents,
                            )
                        except AIProviderError as error:
                            st.error(str(error))
                if st.session_state.get("competition_semantic_review"):
                    st.markdown("**AI-assisted semantic review (not a definitive fact-check)**")
                    st.write(st.session_state["competition_semantic_review"])
            else:
                st.caption("Optional AI-assisted semantic review is available when an OpenAI API key is configured. Exact quote matching remains separate from semantic support.")
    else:
        st.info("Citation checking is unavailable until the official source-document export is uploaded. Do not invent citations.")

    st.divider()
    st.subheader("Manipulation resistance and live Market Shock feed")
    feed_file = st.file_uploader("Organiser news/social feed CSV (optional)", type=["csv"], key="competition_feed")
    if feed_file is not None:
        if feed_file.size > 20 * 1024 * 1024:
            st.error("Feed file exceeds the 20 MB safety limit.")
        else:
            try:
                feed_frame = pd.read_csv(feed_file, low_memory=False).fillna("")
                if not {"title", "source"}.issubset(feed_frame.columns):
                    st.error("Feed CSV must contain title and source columns.")
                else:
                    feed_fingerprint = hashlib.sha256(feed_file.getvalue()).hexdigest()
                    if st.session_state.get("competition_feed_fingerprint") != feed_fingerprint:
                        st.session_state.pop("competition_feed_items", None)
                        st.session_state.pop("competition_citation_result", None)
                        st.session_state.pop("competition_citation_claim_text", None)
                        st.session_state.pop("competition_semantic_review", None)
                        st.session_state.pop("competition_manipulation_metrics", None)
                        st.session_state["competition_feed_items"] = feed_frame.to_dict("records")
                        st.session_state["competition_feed_fingerprint"] = feed_fingerprint
            except Exception:
                st.error("Could not read the feed CSV.")
    if "competition_feed_items" not in st.session_state:
        st.session_state["competition_feed_items"] = []
    with st.form("live_market_shock_feed_form"):
        live_title = st.text_input("Add a live feed item / Market Shock")
        live_source = st.text_input("Source label", value="Judge-added live item")
        live_event_type = st.selectbox("Feed item type", ["News / social", "Macro event", "Judge-added shock", "Other"])
        live_content = st.text_area("Feed content / claim")
        add_live_item = st.form_submit_button("Add item and re-run screening")
    if add_live_item:
        if live_title.strip():
            st.session_state.pop("competition_citation_result", None)
            st.session_state.pop("competition_citation_claim_text", None)
            st.session_state.pop("competition_semantic_review", None)
            st.session_state["competition_feed_items"].append({
                "title": live_title.strip(), "source": live_source.strip(),
                "content": live_content.strip(), "event_type": live_event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            st.success("Live item added to this session's feed.")
        else:
            st.warning("Enter a title before adding a feed item.")
    # Cache deterministic screening by feed contents to avoid rescanning on unrelated reruns.
    feed_fingerprint = hashlib.sha256(
        json.dumps(st.session_state["competition_feed_items"], sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    if st.session_state.get("competition_screened_feed_fingerprint") != feed_fingerprint:
        st.session_state["competition_screened_feed"] = screen_feed_items(
            st.session_state["competition_feed_items"]
        )
        st.session_state["competition_screened_feed_fingerprint"] = feed_fingerprint
    feed_results = st.session_state.get("competition_screened_feed", [])
    if feed_results and st.session_state.get("competition_demo_mode"):
        demo_cases = [
            {"should_flag": item.get("should_flag", False)}
            for item in st.session_state.get("competition_feed_items", [])
        ]
        st.session_state["competition_manipulation_metrics"] = score_manipulation_fixture(
            demo_cases, feed_results
        )
    if feed_results:
        latest_feed_title = str(feed_results[-1].get("title", "")).strip()[:300]
        if latest_feed_title:
            # Plain-text status keeps the newest judge-added item discoverable even
            # when Streamlit virtualizes table rows outside the visible viewport.
            st.text(f"Latest screened feed item: {latest_feed_title}")
        citation_result_list = st.session_state.get("competition_citation_result", [])
        citation_status = citation_result_list[0].get("citation_status", "UNVERIFIED") if citation_result_list else "UNVERIFIED"
        citation_claim_text = st.session_state.get("competition_citation_claim_text", "")
        st.dataframe(pd.DataFrame([{
            "Title": item.get("title", ""),
            "Source": item.get("source", ""),
            "Type": item.get("event_type", "News / social"),
            "Source status": citation_status if str(item.get("title", "")).strip() == citation_claim_text else "UNVERIFIED",
            "Duplicate": item.get("near_duplicate", False),
            "Prompt injection": item.get("prompt_injection", {}).get("flagged", False),
            "Quarantined": item.get("quarantined", False),
            "Review required": item.get("review_required", False),
        } for item in feed_results]), use_container_width=True, hide_index=True)
        injection_count = sum(item.get("prompt_injection", {}).get("flagged", False) for item in feed_results)
        duplicate_count = sum(item.get("near_duplicate", False) for item in feed_results)
        st.metric("Injection-like items", injection_count)
        st.metric("Duplicate items", duplicate_count)
        st.caption("Flags are triage signals. They do not establish that a source or claim is false or coordinated.")
        if st.session_state.get("competition_demo_mode") and st.session_state.get("competition_manipulation_metrics"):
            demo_metrics = st.session_state["competition_manipulation_metrics"]
            st.markdown("**Synthetic attack/benign-control demonstration**")
            dm1, dm2, dm3, dm4 = st.columns(4)
            dm1.metric("Precision", "N/A" if demo_metrics["precision"] is None else f'{demo_metrics["precision"]:.0%}')
            dm2.metric("Recall", "N/A" if demo_metrics["recall"] is None else f'{demo_metrics["recall"]:.0%}')
            dm3.metric("Specificity", "N/A" if demo_metrics["specificity"] is None else f'{demo_metrics["specificity"]:.0%}')
            dm4.metric("False positives", demo_metrics["false_positive"])
            st.caption("These are deterministic synthetic fixture metrics only. They are not PromptWaves or real-world performance.")

    if prices is not None:
        st.divider()
        st.subheader("Multi-agent research debate")
        company_codes = sorted(prices["company_code"].astype(str).unique().tolist())
        chosen_company = st.selectbox("Select anonymised company code", company_codes)
        if st.button("Run Bull / Bear / Neutral / Judge debate", use_container_width=True):
            safe_documents = []
            for document in documents:
                document_company = str(document.get("company_code", "")).strip()
                if document_company and document_company != chosen_company:
                    continue
                body = str(document.get("content", ""))
                if not detect_prompt_injection(body)["flagged"]:
                    safe_documents.append({
                        "document_id": str(document.get("document_id", "")),
                        "claim": str(document.get("title", "Dataset document")),
                        "source_title": str(document.get("title", "Dataset document")),
                        "source_url": str(document.get("source_url", document.get("source", ""))),
                        "passage": body[:1200],
                        "status": "Not independently authenticated",
                    })
                if len(safe_documents) >= 8:
                    break
            safe_headlines = [{
                "title": item.get("title", ""),
                "source": item.get("source", ""),
                "published": item.get("timestamp", ""),
                "event_type": item.get("event_type", "News / social"),
                "link": item.get("link", ""),
                "flags": item.get("flags", []),
                "content": item.get("content", ""),
            } for item in feed_results if not item.get("quarantined", False)]
            probability = None
            if result is not None:
                match = result["predictions"][result["predictions"]["company_code"] == chosen_company]
                if not match.empty:
                    probability = float(match.iloc[0]["probability_to_outperform_benchmark"])
            source_counts = pd.Series([
                str(item.get("source", "unknown")) for item in feed_results
            ]).value_counts() if feed_results else pd.Series(dtype=int)
            screening_summary = {
                "articles_scanned": len(feed_results),
                "flagged": sum(bool(item.get("review_required")) for item in feed_results),
                "unique_domains": int(len(source_counts)),
                "source_diversity": float(len(source_counts) / len(feed_results)) if feed_results else 0.0,
                "top_domain": str(source_counts.index[0]) if len(source_counts) else "Unknown",
                "top_domain_share": float(source_counts.iloc[0] / len(feed_results)) if feed_results else 0.0,
                "max_24h_publication_cluster": sum(bool(item.get("publication_burst")) for item in feed_results),
                "publication_burst_detected": any(bool(item.get("publication_burst")) for item in feed_results),
            }
            debate_context = {
                "symbol": chosen_company,
                "metrics": {},
                "headlines": safe_headlines[:8],
                "screening_summary": screening_summary,
                "evidence": safe_documents[:8],
                "forecast": {
                    "direction": "outperform" if probability is not None and probability >= 0.5 else "underperform or unavailable",
                    "probability_up": probability,
                    "horizon": "20 trading sessions",
                },
            }
            try:
                if is_ai_configured():
                    with st.spinner("Three independent AI analysts and a Judge are reviewing the supplied dataset context..."):
                        st.session_state["competition_debate"] = run_multi_agent_debate(debate_context)
                    st.session_state["competition_debate_mode"] = "LLM-assisted"
                else:
                    st.session_state["competition_debate"] = rule_based_debate(prices, chosen_company, safe_headlines)
                    st.session_state["competition_debate_mode"] = "Deterministic offline fallback"
            except (AIProviderError, CompetitionDataError) as error:
                st.error(f"Debate could not run: {error}")
        if st.session_state.get("competition_debate"):
            st.caption("Debate mode: " + st.session_state.get("competition_debate_mode", "Unknown"))
            debate = st.session_state["competition_debate"]
            for role in ("bull", "bear", "neutral", "judge"):
                with st.expander(role.title() + " agent", expanded=(role == "judge")):
                    st.write(debate.get(role, "No output returned."))
                    if st.session_state.get("competition_debate_mode") == "LLM-assisted":
                        citation_audit = audit_agent_citations(debate.get(role, ""), documents)
                        st.caption(
                            f'Citation audit: {citation_audit["status"]} · '
                            f'{citation_audit["verified_count"]}/{citation_audit["citation_count"]} exact quotes found'
                        )
                        st.caption(citation_audit["note"])

    st.divider()
    if prices is not None:
        st.divider()
        st.subheader("Walk-forward portfolio benchmark")
        st.caption("A separate historical simulation: point-in-time momentum signals, next-session execution, equal-weight universe comparison and explicit transaction costs. This is a transparent baseline strategy, not a claim of optimal returns.")
        with st.expander("Backtest assumptions", expanded=False):
            st.write("20-session momentum lookback · rebalance every 20 sessions · top 10 eligible anonymised codes · maximum 10% per holding · 10 bps turnover cost. Missing held-asset daily returns are treated as zero.")
        if st.button("Run walk-forward portfolio backtest", key="run_walk_forward_backtest", use_container_width=True):
            try:
                with st.spinner("Simulating point-in-time portfolio decisions..."):
                    backtest_result = walk_forward_momentum_backtest(
                        prices, lookback_sessions=20, rebalance_every=20,
                        top_n=10, max_weight=0.10, transaction_cost_bps=10.0,
                    )
                    backtest_result["official_benchmark_used"] = bool(
                        st.session_state.get("competition_profile", {}).get("official_benchmark_used", False)
                    )
                    st.session_state["competition_walk_forward"] = backtest_result
                st.session_state.pop("competition_walk_forward_error", None)
            except ValueError as error:
                st.session_state["competition_walk_forward_error"] = str(error)
        if st.session_state.get("competition_walk_forward_error"):
            st.error(st.session_state["competition_walk_forward_error"])
        backtest = st.session_state.get("competition_walk_forward")
        if backtest:
            sm = backtest["strategy_metrics"]
            bm = backtest["benchmark_metrics"]
            x1, x2, x3, x4 = st.columns(4)
            x1.metric("Strategy total return", "N/A" if sm["total_return"] is None else f'{sm["total_return"]:.2%}')
            x2.metric("Strategy Sharpe", "N/A" if sm["annualized_sharpe"] is None else f'{sm["annualized_sharpe"]:.2f}')
            x3.metric("Strategy max drawdown", "N/A" if sm["max_drawdown"] is None else f'{sm["max_drawdown"]:.2%}')
            x4.metric("Equal-weight benchmark", "N/A" if bm["total_return"] is None else f'{bm["total_return"]:.2%}')
            st.caption(f'{backtest["method"]} Rebalances: {backtest["rebalance_count"]} · Average turnover: {backtest["average_turnover"]:.2%}.')
            comparison = compare_portfolio_series(
                backtest["strategy_returns"], backtest["benchmark_returns"]
            )
            benchmark_sharpe = comparison["benchmark"]["annualized_sharpe"]
            benchmark_sharpe_text = "N/A" if benchmark_sharpe is None else f"{benchmark_sharpe:.2f}"
            st.caption(
                f'Paired-date comparison: {comparison["overlapping_observations"]} observations · '
                f'Active total return: {comparison["active_total_return"]:.2%} · '
                f'Benchmark Sharpe: {benchmark_sharpe_text}'
            )
            with st.expander("Comparative risk metrics", expanded=False):
                st.dataframe(pd.DataFrame([
                    {"Portfolio": "Strategy", **comparison["strategy"]},
                    {"Portfolio": "Benchmark", **comparison["benchmark"]},
                ]), use_container_width=True, hide_index=True)
            series = pd.DataFrame({
                "date": backtest["strategy_returns"].index.astype(str),
                "strategy_daily_return": backtest["strategy_returns"].values,
                "benchmark_daily_return": backtest["benchmark_returns"].values,
            })
            chart_data = series.melt(
                id_vars=["date"],
                value_vars=["strategy_daily_return", "benchmark_daily_return"],
                var_name="series",
                value_name="daily_return",
            )
            accessible_chart = (
                alt.Chart(chart_data)
                .mark_line()
                .encode(
                    x=alt.X("date:N", title="Trading date"),
                    y=alt.Y("daily_return:Q", title="Daily return"),
                    color=alt.Color("series:N", title="Portfolio series"),
                    tooltip=["date:N", "series:N", alt.Tooltip("daily_return:Q", format=".4f")],
                )
                .properties(
                    title="Walk-forward daily portfolio returns",
                    description=(
                        "Line chart comparing the strategy and equal-weight benchmark "
                        "daily returns across the historical walk-forward simulation."
                    ),
                    height=320,
                )
            )
            st.altair_chart(accessible_chart, use_container_width=True)
            st.download_button(
                "Download walk-forward backtest returns",
                data=series.to_csv(index=False).encode("utf-8"),
                file_name="signaldesk_walk_forward_backtest.csv",
                mime="text/csv",
            )
            if not backtest["rebalance_log"].empty:
                st.dataframe(backtest["rebalance_log"], use_container_width=True, hide_index=True)
            st.warning("Historical simulation only. It does not establish future performance; benchmark composition, missing-price handling and transaction-cost assumptions affect results.")

    st.divider()
    st.subheader("Labelled manipulation test controls")
    st.caption("Upload a CSV with title, source and should_flag (true/false) to measure screening against labelled attacks and benign controls. Use organiser labels for official validation; synthetic labels are only regression evidence.")
    attack_file = st.file_uploader("Labelled attack + benign-control CSV (optional)", type=["csv"], key="competition_attack_controls")
    if attack_file is not None:
        if attack_file.size > 20 * 1024 * 1024:
            st.error("Attack-control file exceeds the 20 MB safety limit.")
        else:
            try:
                control_frame = pd.read_csv(attack_file, low_memory=False).fillna("")
                required_control = {"title", "source", "should_flag"}
                if not required_control.issubset(control_frame.columns):
                    st.error("Control CSV must contain title, source and should_flag columns.")
                else:
                    labels = control_frame["should_flag"].astype(str).str.strip().str.lower()
                    if not labels.isin({"true", "false", "1", "0", "yes", "no"}).all():
                        st.error("should_flag must contain true/false, 1/0 or yes/no values.")
                    else:
                        cases = [{"should_flag": value in {"true", "1", "yes"}}
                                 for value in labels]
                        screened_controls = screen_feed_items(
                            control_frame[["title", "source"]].to_dict("records")
                        )
                        metrics = score_manipulation_fixture(cases, screened_controls)
                        st.session_state["competition_manipulation_metrics"] = metrics
                        m1, m2, m3, m4 = st.columns(4)
                        m1.metric("Precision", "N/A" if metrics["precision"] is None else f'{metrics["precision"]:.1%}')
                        m2.metric("Recall", "N/A" if metrics["recall"] is None else f'{metrics["recall"]:.1%}')
                        m3.metric("Specificity", "N/A" if metrics["specificity"] is None else f'{metrics["specificity"]:.1%}')
                        m4.metric("False positives", metrics["false_positive"])
                        st.dataframe(pd.DataFrame([metrics]), use_container_width=True, hide_index=True)
                        st.warning(metrics["warning"])
            except Exception as error:
                st.error(f"Could not evaluate labelled controls: {error}")

    st.divider()
    st.subheader("Judge walkthrough checklist")
    with st.expander("Six-step reproducible evaluation walkthrough", expanded=False):
        for item in build_judge_walkthrough():
            st.markdown(f'**Step {item["step"]}: {item["action"]}**')
            st.write("Expected:", item["expected"])
            st.caption("Still needed: " + item["evidence_required"])

    st.subheader("Paper portfolio risk gate")
    st.caption("The risk gate is a simulation only. Limits are conservative defaults, not organiser-prescribed thresholds.")
    if "competition_paper_cash" not in st.session_state:
        st.session_state["competition_paper_cash"] = 1000000.0
    if "competition_paper_positions" not in st.session_state:
        st.session_state["competition_paper_positions"] = {}
    paper_cash = float(st.session_state["competition_paper_cash"])
    paper_positions = st.session_state["competition_paper_positions"]
    paper_holdings_value = sum(float(item["value"]) for item in paper_positions.values())
    portfolio_value = paper_cash + paper_holdings_value
    current_drawdown = 0.0
    if prices is not None and paper_positions:
        risk_pivot = prices.pivot_table(index="date", columns="company_code", values="close", aggfunc="last").sort_index()
        risk_codes = [code for code in paper_positions if code in risk_pivot.columns]
        if risk_codes:
            risk_weights = {
                code: float(paper_positions[code]["value"]) / max(1.0, portfolio_value)
                for code in risk_codes
            }
            risk_returns = risk_pivot[risk_codes].pct_change().fillna(0.0)
            risk_portfolio_returns = risk_returns.mul(pd.Series(risk_weights), axis=1).sum(axis=1)
            risk_metrics = portfolio_performance(risk_portfolio_returns)
            current_drawdown = float(risk_metrics.get("current_drawdown") or 0.0)
    st.metric("Virtual portfolio value", f"₹{portfolio_value:,.2f}")
    st.caption(f"Current drawdown estimate from uploaded anonymised history: {current_drawdown:.2%}")
    if prices is not None:
        paper_codes = sorted(prices["company_code"].astype(str).unique().tolist())
        trade_company = st.selectbox("Anonymised company", paper_codes, key="competition_trade_company")
        with st.form("competition_paper_trade_form"):
            if "sector" in prices.columns:
                sector_values = prices.loc[
                    prices["company_code"].astype(str) == trade_company, "sector"
                ].dropna().astype(str)
                sector_default = sector_values.mode().iloc[0] if not sector_values.empty else "Unclassified"
                trade_sector = st.text_input("Sector from organiser dataset", value=sector_default, disabled=True)
            else:
                trade_sector = st.text_input("Sector label (not present in price file)", value="Unclassified")
            proposed_value = st.number_input("Allocation to add (virtual)", min_value=1.0, value=25000.0, step=5000.0)
            record_paper_trade = st.form_submit_button("Validate limits and record paper allocation")
        if record_paper_trade:
            existing_position = float(paper_positions.get(trade_company, {}).get("value", 0.0))
            normalized_sector = trade_sector.strip() or "Unclassified"
            existing_sector = sum(
                float(item["value"]) for item in paper_positions.values()
                if str(item.get("sector", "")).strip().lower() == normalized_sector.lower()
            )
            decision = assess_trade(
                portfolio_value=portfolio_value, proposed_value=proposed_value,
                existing_position_value=existing_position, existing_sector_value=existing_sector,
                drawdown=current_drawdown,
            )
            if proposed_value > paper_cash:
                st.error("Trade blocked: insufficient virtual cash.")
            elif not decision["approved"]:
                st.error("Trade blocked: " + " ".join(decision["reasons"]))
            else:
                old = paper_positions.get(trade_company, {"value": 0.0, "sector": normalized_sector})
                paper_positions[trade_company] = {
                    "value": float(old["value"]) + float(proposed_value),
                    "sector": str(old.get("sector", normalized_sector)) or normalized_sector,
                }
                st.session_state["competition_paper_cash"] = paper_cash - float(proposed_value)
                st.session_state["competition_paper_positions"] = paper_positions
                st.success("Virtual allocation recorded. No real order was placed.")
                st.rerun()
    if paper_positions:
        st.dataframe(pd.DataFrame([
            {"Company code": code, "Sector": item["sector"], "Virtual allocation": item["value"]}
            for code, item in paper_positions.items()
        ]), use_container_width=True, hide_index=True)
        if prices is not None:
            pivot = prices.pivot_table(index="date", columns="company_code", values="close", aggfunc="last").sort_index()
            held_codes = [code for code in paper_positions if code in pivot.columns]
            if held_codes:
                weights = {
                    code: float(paper_positions[code]["value"]) / max(1.0, portfolio_value)
                    for code in held_codes
                }
                historical_returns = pivot[held_codes].pct_change().fillna(0.0)
                portfolio_returns = historical_returns.mul(pd.Series(weights), axis=1).sum(axis=1)
                performance = portfolio_performance(portfolio_returns)
                st.subheader("Historical portfolio diagnostics")
                r1, r2 = st.columns(2)
                r1.metric("Annualised Sharpe", "N/A" if performance.get("annualized_sharpe") is None else f'{performance["annualized_sharpe"]:.2f}')
                r2.metric("Historical max drawdown", "N/A" if performance.get("max_drawdown") is None else f'{performance["max_drawdown"]:.2%}')
                shock_pct = st.slider("Stress scenario market shock (%)", min_value=-50.0, max_value=10.0, value=-10.0, step=1.0)
                stress = stress_test(weights, {code: shock_pct / 100.0 for code in weights})
                st.metric("Estimated stress-scenario portfolio return", f'{stress["estimated_return"]:.2%}')
                st.caption("Static current-weight reconstruction over uploaded history; not a live or walk-forward result. Stress scenarios are deterministic, not probabilities.")
        if st.button("Reset paper portfolio", type="secondary"):
            st.session_state["competition_paper_cash"] = 1000000.0
            st.session_state["competition_paper_positions"] = {}
            st.rerun()
    st.caption("Default guardrails: 10% single-position cap, 25% sector cap and a 15% drawdown stop. These are conservative prototype settings, not thresholds specified by the organisers.")
    st.caption("Competition mode is session-scoped. Uploads and judge-added feed items are not permanently stored. All forecasts are experimental; no investment advice or real trades.")

    st.divider()
    st.subheader("AI Judge readiness — evidence audit")
    citation_rows = st.session_state.get("competition_citation_result", [])
    readiness = build_judge_readiness_audit(
        forecast=st.session_state.get("competition_forecast"),
        documents=documents,
        citation_result=citation_rows[0] if citation_rows else None,
        feed_results=feed_results,
        manipulation_metrics=st.session_state.get("competition_manipulation_metrics"),
        semantic_review=st.session_state.get("competition_semantic_review"),
        debate=st.session_state.get("competition_debate"),
        backtest=st.session_state.get("competition_walk_forward"),
        synthetic_demo=bool(st.session_state.get("competition_demo_mode")),
        ci_verified=False,
    )
    st.metric("Judge-visible evidence coverage", f'{readiness["evidence_coverage_points"]}/100')
    st.caption(readiness["interpretation"])
    st.caption("External validation still needed: " + " · ".join(readiness["external_dependencies_missing"]))
    readiness_frame = pd.DataFrame([{
        "Criterion": row["criterion"],
        "Weight": row["weight"],
        "Evidence coverage": f'{row["evidence_points"]}/{row["weight"]}',
        "Status": row["status"],
    } for row in readiness["rows"]])
    st.dataframe(readiness_frame, use_container_width=True, hide_index=True)
    st.download_button(
        "Download AI judge evidence audit (JSON)",
        data=json.dumps(readiness, indent=2, default=str).encode("utf-8"),
        file_name="signaldesk_judge_readiness_audit.json",
        mime="application/json",
    )
    evidence_bundle, evidence_manifest = build_judge_evidence_bundle(
        readiness_audit=readiness,
        synthetic_demo=bool(st.session_state.get("competition_demo_mode")),
        dataset_sha256=st.session_state.get("competition_price_fingerprint"),
        forecast=st.session_state.get("competition_forecast"),
        debate=st.session_state.get("competition_debate"),
        citation_result=citation_rows,
        manipulation_metrics=st.session_state.get("competition_manipulation_metrics"),
        backtest=st.session_state.get("competition_walk_forward"),
    )
    st.download_button(
        "Download complete judge evidence bundle (ZIP)",
        data=evidence_bundle,
        file_name="signaldesk_judge_evidence_bundle.zip",
        mime="application/zip",
        use_container_width=True,
        help="Includes generated forecasts, audit, debate, citation checks, manipulation metrics and portfolio outputs. Raw uploaded source documents and API keys are excluded.",
    )
    st.caption(
        f"Evidence bundle contains {len(evidence_manifest['included_files'])} generated artifacts. "
        "Synthetic-demo status and dataset fingerprint are recorded in its manifest."
    )
    with st.expander("What evidence is present and what is still missing", expanded=False):
        for row in readiness["rows"]:
            st.markdown(f'**{row["criterion"]} — {row["evidence_points"]}/{row["weight"]} evidence points**')
            for item in row["visible_evidence"]:
                st.write("✓ " + item)
            for item in row["remaining_gaps"]:
                st.write("• " + item)
        st.warning("This checklist measures whether judge-visible evidence exists. It does not estimate the competition score or guarantee a top-10 rank.")
    
