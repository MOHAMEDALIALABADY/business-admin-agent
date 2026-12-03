"""Tool handlers. Each returns {"items": [...], "summary": str}. Reads work on the adapter's tables. The three write
handlers only ask the adapter to simulate a change, and the gateway has already checked the operator's approval."""
from datetime import date, timedelta

from .contracts import WRITE_TOOLS
from .report import render


def _day(text):
    return date.fromisoformat(text)


def _bucket(days):
    if days <= 0:
        return "current"
    for limit, name in ((30, "1-30 days"), (60, "31-60 days"), (90, "61-90 days")):
        if days <= limit:
            return name
    return "over 90 days"


BUCKETS = ["current", "1-30 days", "31-60 days", "61-90 days", "over 90 days"]


def sales_summary(adapter, args):
    days = args.get("days", 7)
    start = adapter.as_of - timedelta(days=days - 1)
    rows = [r for r in adapter.rows("sales") if start <= _day(r["date"]) <= adapter.as_of]
    regions = {}
    for row in rows:
        agg = regions.setdefault(row["region"], {"region": row["region"], "amount": 0.0, "units": 0})
        agg["amount"] = round(agg["amount"] + row["amount"], 2)
        agg["units"] += row["units"]
    total = sum(agg["amount"] for agg in regions.values())
    items = sorted(regions.values(), key=lambda agg: -agg["amount"])
    for agg in items:
        agg["share_pct"] = round(100 * agg["amount"] / total, 1) if total else 0.0
    summary = f"{len(rows)} sale(s) in the last {days} days, total {total:,.2f} {adapter.currency}"
    return {"items": items, "summary": summary}


def budget_variance(adapter, args):
    limit = args.get("threshold_pct", 10)
    items = []
    for line in adapter.rows("budget"):
        variance = round(line["actual"] - line["budget"], 2)
        pct = round(100 * variance / line["budget"], 1) if line["budget"] else 0.0
        items.append({"department": line["department"], "category": line["category"], "budget": line["budget"],
                      "actual": line["actual"], "variance": variance, "variance_pct": pct,
                      "status": "over limit" if pct > limit else "within"})
    items.sort(key=lambda row: -row["variance_pct"])
    over = sum(1 for row in items if row["status"] == "over limit")
    return {"items": items, "summary": f"{over} of {len(items)} budget lines over by more than {limit}%"}


def receivables_ageing(adapter, args):
    items, totals = [], dict.fromkeys(BUCKETS, 0.0)
    for inv in adapter.rows("invoices"):
        owed = round(inv["amount"] - inv["paid"], 2)
        if owed <= 0:
            continue
        late = (adapter.as_of - _day(inv["due"])).days
        bucket = _bucket(late)
        totals[bucket] += owed
        items.append({"invoice": inv["id"], "customer": inv["customer"], "outstanding": owed,
                      "days_overdue": max(late, 0), "bucket": bucket})
    items.sort(key=lambda row: -row["days_overdue"])
    parts = [f"{name}: {amount:,.2f}" for name, amount in totals.items() if amount]
    summary = f"{len(items)} unpaid invoice(s), {sum(totals.values()):,.2f} {adapter.currency} outstanding"
    if parts:
        summary += "; " + "; ".join(parts)
    return {"items": items, "summary": summary}


def project_status(adapter, args):
    wanted = args.get("project", "").lower()
    groups = {}
    for task in adapter.rows("tasks"):
        if wanted and task["project"].lower() != wanted:
            continue
        grp = groups.setdefault(task["project"], {"project": task["project"], "tasks": 0, "done": 0,
                                                  "blocked": 0, "overdue": 0})
        grp["tasks"] += 1
        if task["status"] == "done":
            grp["done"] += 1
        if task["status"] == "blocked":
            grp["blocked"] += 1
        if task["status"] != "done" and _day(task["due"]) < adapter.as_of:
            grp["overdue"] += 1
    items = []
    for grp in groups.values():
        grp["percent_done"] = round(100 * grp["done"] / grp["tasks"])
        grp["health"] = "needs attention" if grp["blocked"] or grp["overdue"] else "on track"
        items.append(grp)
    if not items:
        return {"items": [], "summary": "no matching project in the task list"}
    attention = sum(1 for grp in items if grp["health"] != "on track")
    return {"items": items, "summary": f"{len(items)} projects, {attention} need attention"}


def hr_summary(adapter, args):
    horizon = args.get("leave_days", 30)
    end = adapter.as_of + timedelta(days=horizon)
    dept_of = {person["name"]: person["department"] for person in adapter.rows("staff")}
    rows = {}

    def row(dept):
        return rows.setdefault(dept, {"department": dept, "headcount": 0, "leave_approved": 0, "leave_pending": 0})

    for person in adapter.rows("staff"):
        if person["status"] == "active":
            row(person["department"])["headcount"] += 1
    for leave in adapter.rows("leave"):
        if _day(leave["to"]) < adapter.as_of or _day(leave["from"]) > end:
            continue
        target = row(dept_of.get(leave["name"], "unknown"))
        if leave["status"] == "approved":
            target["leave_approved"] += 1
        elif leave["status"] == "pending":
            target["leave_pending"] += 1
    items = sorted(rows.values(), key=lambda r: r["department"])
    staff = sum(r["headcount"] for r in items)
    approved = sum(r["leave_approved"] for r in items)
    pending = sum(r["leave_pending"] for r in items)
    summary = (f"{staff} active staff; leave in the next {horizon} days: {approved} approved, "
               f"{pending} pending approval")
    return {"items": items, "summary": summary}


def inventory_reorder(adapter, args):
    items = []
    for part in adapter.rows("inventory"):
        if part["on_hand"] <= part["reorder_point"]:
            items.append({"sku": part["sku"], "item": part["item"], "on_hand": part["on_hand"],
                          "reorder_point": part["reorder_point"], "order_qty": part["reorder_qty"],
                          "lead_time_days": part["lead_time_days"]})
    items.sort(key=lambda r: r["on_hand"] - r["reorder_point"])
    empty = sum(1 for r in items if r["on_hand"] == 0)
    return {"items": items, "summary": f"{len(items)} items at or below reorder point, {empty} out of stock"}


READS = {
    "sales_summary": sales_summary, "budget_variance": budget_variance, "receivables_ageing": receivables_ageing,
    "project_status": project_status, "hr_summary": hr_summary, "inventory_reorder": inventory_reorder,
}


def management_report(adapter, args):
    days = args.get("days", 7)
    sections = {
        "sales_summary": sales_summary(adapter, {"days": days}),
        "budget_variance": budget_variance(adapter, {}),
        "receivables_ageing": receivables_ageing(adapter, {}),
        "project_status": project_status(adapter, {}),
        "hr_summary": hr_summary(adapter, {}),
        "inventory_reorder": inventory_reorder(adapter, {}),
    }
    text = render(sections, adapter.label, adapter.as_of.isoformat(), adapter.is_sample)
    counts = [{"section": name, "rows": len(result["items"])} for name, result in sections.items()]
    return {"items": counts, "summary": text}


def _write(adapter, action, args):
    result = adapter.apply(action, args["target"])
    return {"items": [result], "summary": result["status"]}


def build_handlers(adapter):
    handlers = {name: (lambda args, fn=fn: fn(adapter, args)) for name, fn in READS.items()}
    handlers["management_report"] = lambda args: management_report(adapter, args)
    handlers.update({name: (lambda args, name=name: _write(adapter, name, args)) for name in WRITE_TOOLS})
    return handlers
