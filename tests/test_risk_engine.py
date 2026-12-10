import unittest

from risk_engine import evaluate_buy_order


class RiskEngineTests(unittest.TestCase):
    def test_approves_order_within_cash_and_both_limits(self):
        result = evaluate_buy_order(1000, 5000, 1000, 1500, 10000, 20, 40)
        self.assertTrue(result["approved"])
        self.assertEqual(result["reasons"], [])
        self.assertAlmostEqual(result["projected_stock_exposure_pct"], 20)
        self.assertAlmostEqual(result["projected_sector_exposure_pct"], 25)

    def test_rejects_insufficient_cash(self):
        result = evaluate_buy_order(6000, 5000, 0, 0, 10000, 20, 40)
        self.assertFalse(result["approved"])
        self.assertIn("insufficient virtual cash", result["reasons"][0])

    def test_rejects_single_stock_limit(self):
        result = evaluate_buy_order(1500, 5000, 1000, 1000, 10000, 20, 40)
        self.assertFalse(result["approved"])
        self.assertTrue(any("single-stock" in reason for reason in result["reasons"]))

    def test_rejects_sector_limit(self):
        result = evaluate_buy_order(1000, 5000, 0, 3500, 10000, 20, 40)
        self.assertFalse(result["approved"])
        self.assertTrue(any("sector exposure" in reason for reason in result["reasons"]))

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            evaluate_buy_order(-1, 1000, 0, 0, 10000, 20, 40)
        with self.assertRaises(ValueError):
            evaluate_buy_order(100, 1000, 0, 0, 10000, 120, 40)
        with self.assertRaises(ValueError):
            evaluate_buy_order(float("nan"), 1000, 0, 0, 10000, 20, 40)
        with self.assertRaises(ValueError):
            evaluate_buy_order(100, 1000, 0, 0, 0, 20, 40)


if __name__ == "__main__":
    unittest.main()
