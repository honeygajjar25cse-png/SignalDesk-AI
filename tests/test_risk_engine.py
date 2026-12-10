import unittest

from risk_engine import evaluate_buy_order, evaluate_sell_order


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

    def test_approves_valid_paper_sell(self):
        result = evaluate_sell_order(10, 4, 125.0)
        self.assertTrue(result["approved"])
        self.assertEqual(result["quantity"], 4)
        self.assertEqual(result["sale_value"], 500.0)

    def test_rejects_oversell_zero_and_non_finite_sell_inputs(self):
        from risk_engine import evaluate_sell_order
        for values in ((3, 4, 100), (3, 0, 100), (3, 1.5, 100), (3, 1, float("nan")), (3, 1, 0), (True, 1, 100)):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    evaluate_sell_order(*values)

    def test_buy_inputs_reject_booleans_and_non_numeric_values(self):
        for values in (
            (True, 1000, 0, 0, 10000, 20, 40),
            ("not-a-number", 1000, 0, 0, 10000, 20, 40),
            (100, 1000, 0, 0, float("inf"), 20, 40),
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    evaluate_buy_order(*values)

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
