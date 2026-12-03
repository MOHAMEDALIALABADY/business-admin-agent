import unittest

from business_admin_agent.adapter import MockAdapter
from business_admin_agent.tools import build_handlers


class ReadToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = build_handlers(MockAdapter())

    def test_sales_window_and_total(self):
        result = self.h["sales_summary"]({"days": 7})
        self.assertEqual(result["summary"], "10 sale(s) in the last 7 days, total 34,850.00 USD")
        self.assertAlmostEqual(sum(row["amount"] for row in result["items"]), 34850.0)

    def test_budget_lines_over_threshold(self):
        result = self.h["budget_variance"]({"threshold_pct": 10})
        self.assertEqual(result["summary"], "4 of 8 budget lines over by more than 10%")
        self.assertEqual(result["items"][0]["category"], "Software")

    def test_receivables_ageing_buckets(self):
        result = self.h["receivables_ageing"]({})
        self.assertEqual(len(result["items"]), 7)
        self.assertAlmostEqual(sum(row["outstanding"] for row in result["items"]), 23380.0)
        oldest = result["items"][0]
        self.assertEqual((oldest["invoice"], oldest["bucket"]), ("INV-2026", "over 90 days"))

    def test_project_health(self):
        result = self.h["project_status"]({})
        self.assertEqual(len(result["items"]), 3)
        self.assertTrue(all(row["health"] == "needs attention" for row in result["items"]))
        one = self.h["project_status"]({"project": "ERP rollout"})
        self.assertEqual(one["items"][0]["blocked"], 1)
        self.assertEqual(self.h["project_status"]({"project": "Nothing"})["items"], [])

    def test_headcount_and_leave(self):
        result = self.h["hr_summary"]({"leave_days": 30})
        self.assertEqual(result["summary"],
                         "9 active staff; leave in the next 30 days: 2 approved, 1 pending approval")

    def test_inventory_reorder(self):
        result = self.h["inventory_reorder"]({})
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["items"][0]["sku"], "SKU-300")
        self.assertIn("1 out of stock", result["summary"])

    def test_management_report_names_sample_data(self):
        result = self.h["management_report"]({"days": 7})
        text = result["summary"]
        self.assertTrue(text.startswith("# Weekly management report"))
        self.assertIn("sample data (invented, not a real company)", text)
        self.assertIn("invented sample figures", text)
        self.assertEqual(len(result["items"]), 6)


if __name__ == "__main__":
    unittest.main()
