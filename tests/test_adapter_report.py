import tempfile
import unittest
from pathlib import Path

from business_admin_agent.adapter import TABLES, CsvAdapter, MockAdapter
from business_admin_agent.gateway import ToolFailure

HEADERS = {
    "sales": "date,region,product,amount,units", "expenses": "id,date,category,department,amount,status",
    "budget": "department,category,budget,actual", "invoices": "id,customer,issued,due,amount,paid",
    "tasks": "id,title,project,owner,status,due", "staff": "name,department,status",
    "leave": "name,type,from,to,days,status",
    "inventory": "sku,item,on_hand,reorder_point,reorder_qty,lead_time_days,unit_cost",
}


def write_folder(folder, overrides=None):
    overrides = overrides or {}
    for name in TABLES:
        if name in overrides:
            text = overrides[name]
        else:
            text = HEADERS[name] + "\n"
        (folder / f"{name}.csv").write_text(text, encoding="utf-8")


class AdapterTests(unittest.TestCase):
    def test_csv_loads_numbers_and_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_folder(folder, {"sales": HEADERS["sales"] + "\n2026-11-20,North,Mug,1250.5,4\n"})
            adapter = CsvAdapter(folder, "2026-11-30", "EUR")
            row = adapter.rows("sales")[0]
            self.assertEqual(row["amount"], 1250.5)
            self.assertEqual(row["units"], 4)
            self.assertEqual(adapter.currency, "EUR")
            self.assertEqual(adapter.missing, [])
            self.assertEqual(adapter.label, "your CSV files")

    def test_missing_files_are_recorded_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_folder(folder)
            (folder / "budget.csv").unlink()
            adapter = CsvAdapter(folder, "2026-11-30")
            self.assertEqual(adapter.missing, ["budget.csv"])
            self.assertEqual(adapter.rows("budget"), [])

    def test_bad_number_stops_the_load_with_a_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_folder(folder, {"sales": HEADERS["sales"] + "\n2026-11-20,North,Mug,abc,4\n"})
            with self.assertRaisesRegex(ValueError, "sales.csv line 2"):
                CsvAdapter(folder, "2026-11-30")

    def test_missing_column_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_folder(folder, {"sales": "date,region,product,amount\n"})
            with self.assertRaisesRegex(ValueError, "missing column.*units"):
                CsvAdapter(folder, "2026-11-30")

    def test_missing_folder(self):
        with self.assertRaises(ValueError):
            CsvAdapter("/nonexistent/business-admin-folder", "2026-11-30")

    def test_writes_are_simulated_and_checked(self):
        adapter = MockAdapter()
        result = adapter.apply("approve_expense", "EXP-1040")
        self.assertEqual(result["status"], "simulated")
        expense = next(row for row in adapter.rows("expenses") if row["id"] == "EXP-1040")
        self.assertEqual(expense["status"], "pending")
        with self.assertRaises(ToolFailure):
            adapter.apply("draft_payment_reminder", "INV-0000")


if __name__ == "__main__":
    unittest.main()
