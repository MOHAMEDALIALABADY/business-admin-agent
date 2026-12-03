"""Command line. Invented sample data by default. Use --source csv --data-dir FOLDER to read your own exports (reads only).
A write runs only when --apply and a matching --approve name the same change id, tool and target."""
import argparse
import sys

from .adapter import CsvAdapter, MockAdapter
from .audit import AuditLog
from .contracts import WRITE_TOOLS
from .gateway import Gateway
from .loop import run
from .planner import OfflinePlanner
from .tools import build_handlers


def build_parser():
    parser = argparse.ArgumentParser(prog="business_admin_agent", description=__doc__)
    parser.add_argument("question", help="what to check, in English or Arabic")
    parser.add_argument("--source", choices=["mock", "csv"], default="mock")
    parser.add_argument("--data-dir", help="folder with sales.csv, expenses.csv, ... (for --source csv)")
    parser.add_argument("--as-of", help="report date, YYYY-MM-DD (default: sample date, or today for CSV)")
    parser.add_argument("--currency", help="currency label (default USD)")
    parser.add_argument("--days", type=int, default=7, help="sales window in days")
    parser.add_argument("--threshold-pct", type=int, default=10, help="budget overspend limit in percent")
    parser.add_argument("--leave-days", type=int, default=30, help="look-ahead window for leave")
    parser.add_argument("--project", help="limit project status to one project name")
    parser.add_argument("--apply", nargs=3, metavar=("CHANGE_ID", "TOOL", "TARGET"),
                        help="request a change; it runs only with a matching --approve")
    parser.add_argument("--approve", nargs=3, metavar=("CHANGE_ID", "TOOL", "TARGET"),
                        help="operator approval for exactly one change")
    parser.add_argument("--audit", help="write the hash-chained audit trail to this file")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    for flag, pair in (("--apply", args.apply), ("--approve", args.approve)):
        if pair and pair[1] not in WRITE_TOOLS:
            parser.error(f"{flag} tool must be one of: {', '.join(sorted(WRITE_TOOLS))}")
    if args.source == "csv" and not args.data_dir:
        parser.error("--data-dir is needed with --source csv")
    try:
        if args.source == "csv":
            adapter = CsvAdapter(args.data_dir, args.as_of, args.currency or "USD")
        else:
            adapter = MockAdapter(as_of=args.as_of, currency=args.currency)
    except ValueError as err:
        print(f"cannot start: {err}", file=sys.stderr)
        return 1
    approvals = {}
    if args.approve:
        change_id, tool, target = args.approve
        approvals[change_id] = (tool, target)
    params = {"days": args.days, "threshold_pct": args.threshold_pct, "leave_days": args.leave_days}
    if args.project:
        params["project"] = args.project
    if args.apply:
        params["apply"] = tuple(args.apply)
    audit = AuditLog(args.audit)
    gateway = Gateway(build_handlers(adapter), audit, approvals)
    result = run(args.question, OfflinePlanner(args.question, params), gateway, audit)
    print(f"status: {result.status} ({result.reason})")
    if result.denied:
        print("not done, needs operator approval: " + ", ".join(sorted(set(result.denied))))
    if result.failed:
        print("could not be done (bad or unknown id, see audit): " + ", ".join(sorted(set(result.failed))))
    if adapter.missing:
        print("files not found (treated as empty): " + ", ".join(adapter.missing))
    print()
    print(result.summary or "Nothing was produced.")
    return 0 if result.status == "answered" and not result.failed else 2
