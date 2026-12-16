import json
import sqlite3
import unittest
from unittest.mock import patch

from finance import brief, choose_focus, report, seed


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.row_factory = sqlite3.Row
        seed(self.conn)

    def test_sql_variance_and_rank(self):
        data = report(self.conn, "2025-12")
        rows = data["department_variances"]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["cost_center"], "AI-001")
        self.assertEqual(rows[0]["variance_usd"], rows[0]["actual_usd"] - rows[0]["budget_usd"])
        amounts = [abs(row["variance_usd"]) for row in rows]
        self.assertEqual(amounts, sorted(amounts, reverse=True))
        self.assertIn("AI-001", brief(data)[1])

    def test_forecast_is_as_of_requested_month(self):
        original = report(self.conn, "2025-11")
        self.conn.execute("UPDATE monthly_spend SET actual_usd = 0 WHERE month = '2025-12'")
        self.assertEqual(original, report(self.conn, "2025-11"))
        self.assertEqual(original["forecast"]["target_month"], "2025-12")
        january = report(self.conn, "2025-12")["forecast"]
        self.assertEqual(january["target_month"], "2026-01")
        total = self.conn.execute(
            "SELECT SUM(actual_usd) FROM monthly_spend WHERE month = '2025-01'"
        ).fetchone()[0]
        self.assertEqual(january["seasonal_naive_usd"], total)

    def test_backtest_benchmarks_both_methods_on_the_same_six_months(self):
        forecast = report(self.conn, "2025-12")["forecast"]
        self.assertEqual((forecast["test_start"], forecast["test_end"]), ("2025-07", "2025-12"))
        totals = dict(self.conn.execute("SELECT month, SUM(actual_usd) FROM monthly_spend GROUP BY month"))
        expected = sum(abs(totals[f"2025-{m:02}"] - totals[f"2024-{m:02}"]) for m in range(7, 13)) / 6
        self.assertEqual(forecast["seasonal_mae_usd"], round(expected, 2))
        self.assertGreater(forecast["baseline_mae_usd"], 0)

    def test_early_and_unknown_months(self):
        self.assertIsNone(report(self.conn, "2024-05")["forecast"])
        self.assertIsNotNone(report(self.conn, "2024-06")["forecast"])
        with self.assertRaisesRegex(ValueError, "No synthetic data"):
            report(self.conn, "2026-01")

    def test_local_model_can_only_select_known_evidence(self):
        data = report(self.conn, "2025-12")
        with patch("finance.urllib.request.build_opener") as factory:
            opener = factory.return_value
            reply = opener.open.return_value.__enter__.return_value
            reply.read.return_value = json.dumps({"response": '{"cost_center":"GF-202"}'})
            self.assertEqual(choose_focus(data, "How did GeForce do?", "test-model"), "GF-202")
            self.assertIn("GF-202", brief(data, "GF-202")[1])
            request = opener.open.call_args.args[0]
            self.assertTrue(request.full_url.startswith("http://127.0.0.1:"))
            self.assertFalse(json.loads(request.data)["stream"])
            reply.read.return_value = json.dumps({"response": '{"cost_center":"unknown"}'})
            self.assertIsNone(choose_focus(data, "show a variance", "test-model"))
            opener.open.side_effect = TimeoutError
            self.assertIsNone(choose_focus(data, "show a variance", "test-model"))


if __name__ == "__main__":
    unittest.main()
