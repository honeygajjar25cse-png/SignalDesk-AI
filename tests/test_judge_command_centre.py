"""Tests for the judge command-centre artifact summary."""
from signaldesk_judge_centre import build_judge_centre_snapshot


def test_empty_snapshot_reports_missing_artifacts_and_unverified_gates():
    snapshot = build_judge_centre_snapshot()
    assert snapshot["dataset"]["status"] == "MISSING"
    assert snapshot["forecast"]["status"] == "MISSING"
    assert snapshot["external_verification"]["ci"] == "VERIFY IN GITHUB ACTIONS"
    assert snapshot["external_verification"]["deployment"] == "NOT VERIFIED IN THIS SESSION"
    assert snapshot["audit"]["evidence_coverage_points"] <= 100


def test_synthetic_snapshot_is_never_labelled_official():
    snapshot = build_judge_centre_snapshot(
        profile={"company_count": 50, "date_count": 200, "official_benchmark_used": False},
        forecast={"test_count": 30, "brier_score": 0.2, "baseline_brier": 0.24},
        documents=[{"document_id": "SYN-1"}],
        citation_result=[{"citation_status": "QUOTE_MATCHED", "citation_checks": []}],
        synthetic_demo=True,
    )
    assert snapshot["dataset"]["status"] == "LOADED"
    assert snapshot["dataset"]["official_benchmark"] is False
    assert snapshot["synthetic_demo"] is True
    assert snapshot["external_verification"]["official_dataset"] == "REQUIRED"
    assert snapshot["forecast"]["observations"] == 30
