"""Tests for transparent AI-judge evidence readiness scoring."""
import unittest

from signaldesk_judge_audit import build_judge_readiness_audit


class JudgeReadinessAuditTests(unittest.TestCase):
    def test_demo_artifacts_are_counted_but_external_gaps_remain(self):
        audit = build_judge_readiness_audit(
            forecast={
                "brier_score": 0.22, "baseline_brier": 0.25,
                "calibration_bins": [{"predicted": 0.5, "observed": 0.48}],
                "dataset_sha256": "abc", "generated_at_utc": "2026-12-10T00:00:00Z",
                "official_benchmark_used": False, "interpretation": "Synthetic demo only.",
            },
            documents=[{"document_id": "SYN-1"}],
            citation_result={
                "citation_status": "QUOTE_MATCHED",
                "citation_checks": [{"document_id": "SYN-1", "source_url_valid": False}],
            },
            feed_results=[
                {"prompt_injection": {"flagged": True}, "near_duplicate": False},
                {"prompt_injection": {"flagged": False}, "near_duplicate": True},
            ],
            manipulation_metrics={"cases": 2},
            debate={"bull": "Bull", "bear": "Bear", "neutral": "Neutral", "judge": "Judge"},
            backtest={
                "transaction_cost_bps": 10,
                "strategy_metrics": {"total_return": 0.1},
                "benchmark_metrics": {"total_return": 0.05},
                "official_benchmark_used": False,
            },
            synthetic_demo=True,
            ci_verified=False,
        )
        self.assertEqual(len(audit["rows"]), 6)
        self.assertGreater(audit["evidence_coverage_points"], 0)
        self.assertLessEqual(audit["evidence_coverage_points"], 100)
        self.assertTrue(audit["synthetic_demo"])
        self.assertIn("Official organiser dataset and target definition", audit["external_dependencies_missing"])
        citation = next(row for row in audit["rows"] if row["criterion"] == "Citation faithfulness")
        self.assertTrue(any("semantic support" in gap.lower() for gap in citation["remaining_gaps"]))
        forecast = next(row for row in audit["rows"] if row["criterion"] == "Forecast calibration")
        self.assertTrue(any("Official benchmark" in gap for gap in forecast["remaining_gaps"]))

    def test_no_artifacts_means_zero_coverage_and_explicit_missing_items(self):
        audit = build_judge_readiness_audit()
        self.assertEqual(audit["evidence_coverage_points"], 6)
        self.assertEqual(audit["maximum_points"], 100)
        self.assertIn("not an AI evaluator score", audit["interpretation"])
        self.assertTrue(all(row["status"] in {"READY", "PARTIAL", "MISSING"} for row in audit["rows"]))

    def test_ci_points_are_only_awarded_when_explicitly_verified(self):
        without_ci = build_judge_readiness_audit()
        with_ci = build_judge_readiness_audit(ci_verified=True)
        self.assertEqual(with_ci["evidence_coverage_points"] - without_ci["evidence_coverage_points"], 4)


if __name__ == "__main__":
    unittest.main()
