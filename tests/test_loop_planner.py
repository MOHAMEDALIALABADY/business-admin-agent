import unittest

from business_admin_agent.adapter import MockAdapter
from business_admin_agent.audit import AuditLog
from business_admin_agent.gateway import Gateway
from business_admin_agent.loop import Limits, run
from business_admin_agent.planner import OfflinePlanner
from business_admin_agent.tools import build_handlers


class Scripted:
    """Fixed sequence of proposals, for testing the loop's limits and stop rules."""
    name = "scripted"

    def __init__(self, proposals):
        self.proposals = list(proposals)

    def propose(self, state):
        return self.proposals.pop(0) if self.proposals else {"action": "finish"}


def make(approvals=None):
    audit = AuditLog()
    return Gateway(build_handlers(MockAdapter()), audit, approvals), audit


class PlannerTests(unittest.TestCase):
    def test_english_keywords(self):
        self.assertEqual(OfflinePlanner("show sales for the week").plan, ["sales_summary"])
        self.assertEqual(OfflinePlanner("overdue invoices").plan, ["receivables_ageing"])

    def test_arabic_keywords(self):
        self.assertEqual(OfflinePlanner("ما هي المبيعات؟").plan, ["sales_summary"])
        self.assertEqual(OfflinePlanner("أعطني تقرير الأسبوع").plan, ["management_report"])
        self.assertEqual(OfflinePlanner("حالة المخزون").plan, ["inventory_reorder"])

    def test_unknown_question_gets_the_report(self):
        self.assertEqual(OfflinePlanner("hello").plan, ["management_report"])

    def test_write_is_only_proposed_when_requested(self):
        planner = OfflinePlanner("approve expense", {"apply": ("CHG-1", "approve_expense", "EXP-1040")})
        self.assertEqual(planner.plan[-1], "approve_expense")
        self.assertNotIn("approve_expense", OfflinePlanner("approve expense").plan)


class LoopTests(unittest.TestCase):
    def test_read_question_is_answered(self):
        gw, audit = make()
        result = run("sales", OfflinePlanner("sales this week"), gw, audit)
        self.assertEqual(result.status, "answered")
        self.assertIn("## Sales", result.summary)
        self.assertEqual(audit.events[-1]["event"], "run_end")

    def test_write_without_approval_is_reported_not_done(self):
        gw, audit = make()
        plan = Scripted([{"action": "tool", "tool": "approve_expense", "args": {"change_id": "CHG-1",
                                                                                "target": "EXP-1040"}}])
        result = run("approve", plan, gw, audit)
        self.assertEqual(result.status, "handoff")
        self.assertEqual(result.denied, ["approve_expense"])
        self.assertNotIn("Approved changes", result.summary)

    def test_approved_write_is_listed_as_simulated(self):
        gw, audit = make({"CHG-1": ("approve_expense", "EXP-1040")})
        planner = OfflinePlanner("approve expense", {"apply": ("CHG-1", "approve_expense", "EXP-1040")})
        result = run("approve expense", planner, gw, audit)
        self.assertIn("Approved changes (simulated)", result.summary)
        self.assertIn("nothing was changed in any system", result.summary)

    def test_bad_proposals_stop_after_stall_limit(self):
        gw, audit = make()
        plan = Scripted([{"action": "run"}, {"action": "run"}, {"action": "finish"}])
        result = run("x", plan, gw, audit)
        self.assertEqual((result.status, result.reason), ("handoff", "no usable proposals from the planner"))

    def test_tool_call_budget(self):
        gw, audit = make()
        call = {"action": "tool", "tool": "inventory_reorder", "args": {}}
        result = run("x", Scripted([call] * 5), gw, audit, Limits(max_steps=5, max_tool_calls=2))
        self.assertEqual(result.reason, "tool-call budget used up")

    def test_step_limit(self):
        gw, audit = make()
        call = {"action": "tool", "tool": "inventory_reorder", "args": {}}
        result = run("x", Scripted([call] * 5), gw, audit, Limits(max_steps=2, max_tool_calls=10))
        self.assertEqual((result.status, result.reason), ("handoff", "step limit reached"))

    def test_time_limit(self):
        gw, audit = make()
        ticks = iter([0.0, 500.0])
        result = run("x", Scripted([]), gw, audit, Limits(timeout_s=120), clock=lambda: next(ticks))
        self.assertEqual(result.reason, "time limit reached")


if __name__ == "__main__":
    unittest.main()
