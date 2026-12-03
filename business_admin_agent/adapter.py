"""Thin data adapters. The mock serves invented sample company data offline (default). The CSV adapter reads your own
exports from one folder, one file per table. Neither adapter writes to any system: an approved change is only
simulated, and the result says so."""
import csv
import json
from datetime import date
from pathlib import Path

from .gateway import ToolFailure

SAMPLE = Path(__file__).with_name("sample_company.json")
TABLES = ("sales", "expenses", "budget", "invoices", "tasks", "staff", "leave", "inventory")
MONEY = {"amount", "budget", "actual", "paid", "unit_cost"}
COUNTS = {"units", "on_hand", "reorder_point", "reorder_qty", "lead_time_days", "days"}
DATES = {"date", "issued", "due", "from", "to"}
WRITE_CHECKS = {"approve_expense": ("expenses", "id"), "draft_payment_reminder": ("invoices", "id")}
REQUIRED = {
    "sales": ("date", "region", "product", "amount", "units"),
    "expenses": ("id", "date", "category", "department", "amount", "status"),
    "budget": ("department", "category", "budget", "actual"),
    "invoices": ("id", "customer", "issued", "due", "amount", "paid"),
    "tasks": ("id", "title", "project", "owner", "status", "due"),
    "staff": ("name", "department", "status"),
    "leave": ("name", "type", "from", "to", "days", "status"),
    "inventory": ("sku", "item", "on_hand", "reorder_point", "reorder_qty", "lead_time_days", "unit_cost"),
}


class BaseAdapter:
    is_sample = False
    label = ""

    def __init__(self, tables, as_of, currency):
        self.tables = tables
        self.as_of = as_of
        self.currency = currency
        self.missing = []

    def rows(self, name):
        return [dict(row) for row in self.tables.get(name, [])]

    def apply(self, action, target):
        """Simulated only: no adapter in this build writes to a system."""
        table, field = WRITE_CHECKS.get(action, (None, None))
        if table and not any(row.get(field) == target for row in self.tables[table]):
            raise ToolFailure(f"{field} not found in {table}")
        return {"status": "simulated", "action": action, "target": target,
                "note": "nothing was changed in any system"}


class MockAdapter(BaseAdapter):
    is_sample = True
    label = "sample data (invented, not a real company)"

    def __init__(self, path=SAMPLE, as_of=None, currency=None):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        super().__init__({name: data[name] for name in TABLES}, date.fromisoformat(as_of or data["as_of"]),
                         currency or data["currency"])


class CsvAdapter(BaseAdapter):
    label = "your CSV files"

    def __init__(self, folder, as_of=None, currency="USD"):
        folder = Path(folder)
        if not folder.is_dir():
            raise ValueError("data folder not found")
        tables, missing = {}, []
        for name in TABLES:
            path = folder / f"{name}.csv"
            if not path.exists():
                missing.append(f"{name}.csv")
                tables[name] = []
                continue
            with path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                fields = {(f or "").strip().lower() for f in (reader.fieldnames or [])}
                absent = [col for col in REQUIRED[name] if col not in fields]
                if absent:
                    raise ValueError(f"{name}.csv is missing column(s): {', '.join(absent)}")
                tables[name] = [_convert(name, row, line) for line, row in enumerate(reader, start=2)]
        super().__init__(tables, date.fromisoformat(as_of) if as_of else date.today(), currency)
        self.missing = missing


def _convert(table, row, line):
    """Numbers and dates are checked when the file loads, so a bad cell stops the run before any report."""
    clean = {}
    for key, value in row.items():
        if key is None:
            continue
        name, text = key.strip().lower(), (value or "").strip()
        try:
            if name in MONEY:
                text = float(text or 0)
            elif name in COUNTS:
                text = int(float(text or 0))
            elif name in DATES:
                date.fromisoformat(text)
        except ValueError:
            raise ValueError(f"{table}.csv line {line}: bad value in column '{name}'") from None
        clean[name] = text
    return clean
