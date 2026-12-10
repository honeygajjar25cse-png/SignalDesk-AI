import io
import json
import unittest
import zipfile

import pandas as pd

from signaldesk_evidence_bundle import build_judge_evidence_bundle


class JudgeEvidenceBundleTests(unittest.TestCase):
    def test_bundle_contains_reproducible_outputs_and_privacy_manifest(self):
        returns = pd.Series([0.01, -0.02], index=pd.to_datetime(["2025-01-02", "2025-01-03"]))
        benchmark = pd.Series([0.005, -0.01], index=returns.index)
        backtest = {
            "strategy_returns": returns,
            "benchmark_returns": benchmark,
            "rebalance_log": pd.DataFrame([{"signal_date": "2025-01-01", "turnover": 0.2}]),
            "transaction_cost_bps": 10.0,
            "strategy_metrics": {"total_return": -0.0102},
        }
        payload, manifest = build_judge_evidence_bundle(
            readiness_audit={"evidence_coverage_points": 42},
            synthetic_demo=True,
            dataset_sha256="a" * 64,
            forecast={"brier_score": 0.21, "predictions": [{"company_code": "SIM-1", "probability": 0.6}]},
            debate={"bull": "positive", "bear": "negative"},
            citation_result=[{"citation_status": "QUOTE_MATCHED"}],
            manipulation_metrics={"cases": 4, "false_positive": 1},
            backtest=backtest,
        )
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            names = set(archive.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("judge_readiness_audit.json", names)
            self.assertIn("forecast/predictions.csv", names)
            self.assertIn("portfolio/backtest_returns.csv", names)
            loaded_manifest = json.loads(archive.read("manifest.json"))
            self.assertTrue(loaded_manifest["synthetic_demo"])
            self.assertFalse(loaded_manifest["privacy"]["raw_uploaded_source_documents_included"])
            self.assertNotIn("source_documents.csv", names)
        self.assertEqual(manifest["dataset_sha256"], "a" * 64)

    def test_bundle_rejects_invalid_dataset_fingerprint(self):
        with self.assertRaises(ValueError):
            build_judge_evidence_bundle(
                readiness_audit={}, synthetic_demo=False, dataset_sha256="not-a-sha"
            )

    def test_bundle_requires_audit_mapping(self):
        with self.assertRaises(TypeError):
            build_judge_evidence_bundle(readiness_audit=[], synthetic_demo=False)


if __name__ == "__main__":
    unittest.main()
