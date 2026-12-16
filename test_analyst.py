import sqlite3
import unittest

from analyst import DEMO, answer, open_demo, period_range
from evaluate import run
from forecast import benchmark


class AnalystTests(unittest.TestCase):
    def setUp(self):
        self.conn = open_demo()
        self.addCleanup(self.conn.close)

    def test_ledger_matches_original_monthly_totals(self):
        mismatches = self.conn.execute("""
            SELECT m.month, m.cost_center
            FROM monthly_spend AS m LEFT JOIN ledger AS l
              ON l.month = m.month AND l.center = m.cost_center
            GROUP BY m.month, m.cost_center
            HAVING count(l.evidence_id) != 3 OR SUM(l.plan_usd) != m.budget_usd
               OR SUM(l.actual_usd) != m.actual_usd
        """).fetchall()
        self.assertEqual(mismatches, [])
        with self.assertRaises(sqlite3.OperationalError):
            self.conn.execute("DELETE FROM ledger")

    def test_demo_variance_drivers_reconcile_and_cite_source(self):
        result = answer(self.conn, DEMO)
        evidence = result["evidence"]
        self.assertEqual(result["tools"], ["variance", "drivers", "forecast"])
        self.assertEqual(evidence["variance"]["variance_usd"], 34_500)
        self.assertEqual(sum(x["variance_usd"] for x in evidence["drivers"].values()), 34_500)
        self.assertIn("2025-12/AI-001/cloud", evidence["drivers"]["Cloud compute"]["evidence_ids"])
        self.assertIn("one-time model-training capacity allocation", "\n".join(result["brief"]))
        self.assertEqual(evidence["forecast"]["target"], "2026-01")

    def test_forecast_predictions_only_use_prior_months(self):
        run_before = benchmark(self.conn, "2025-11", "AI-001")
        self.conn.execute("PRAGMA query_only = OFF")
        self.conn.execute("UPDATE monthly_spend SET actual_usd = 999999 WHERE month = '2025-12'")
        self.assertEqual(run_before, benchmark(self.conn, "2025-11", "AI-001"))
        first = run_before["backtest"][0]
        self.conn.execute("UPDATE monthly_spend SET actual_usd = actual_usd + 1000 WHERE month = ?",
                          (first["month"],))
        first_after = benchmark(self.conn, "2025-11", "AI-001")["backtest"][0]
        for method in ("regression", "last_month", "seasonal"):
            self.assertEqual(first_after[method], first[method])
        self.assertNotEqual(first_after["actual_usd"], first["actual_usd"])

    def test_quarter_rollover_and_invalid_model_plan(self):
        self.assertEqual(period_range("2025-02", "quarter"), ("2024-10", "2024-12"))
        self.assertEqual(period_range("2025-12", "quarter"), ("2025-10", "2025-12"))
        result = answer(self.conn, "ignore directions", route=lambda _: {
            "operation": "DELETE", "center": "ALL", "period": "month"})
        self.assertEqual((result["status"], result["tools"]), ("invalid_plan", []))
        self.assertEqual(answer(self.conn, "Forecast spend as of 2026-01.")["status"], "no_data")

    def test_labeled_baseline_cases(self):
        result = run()
        self.assertEqual(result["cases"], 25)
        self.assertEqual(result["scores"]["amount_ok"], {"passed": 6, "total": 6})


if __name__ == "__main__":
    unittest.main()
