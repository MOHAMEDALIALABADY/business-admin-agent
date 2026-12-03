import unittest

from business_admin_agent.adapter import MockAdapter
from business_admin_agent.audit import AuditLog, verify
from business_admin_agent.contracts import ContractError
from business_admin_agent.gateway import Gateway, ToolDenied, ToolFailure
from business_admin_agent.tools import build_handlers

APPROVED = {"CHG-1": ("approve_expense", "EXP-1040")}


def make_gateway(approvals=None):
    audit = AuditLog()
    return Gateway(build_handlers(MockAdapter()), audit, approvals), audit


class PolicyGatewayTests(unittest.TestCase):
    def test_reads_need_no_approval(self):
        gw, _ = make_gateway()
        self.assertIn("items", gw.call("sales_summary", {"days": 7}, 1))

    def test_write_denied_without_approval(self):
        gw, audit = make_gateway()
        with self.assertRaises(ToolDenied):
            gw.call("approve_expense", {"change_id": "CHG-1", "target": "EXP-1040"}, 1)
        self.assertEqual(audit.events[-1]["decision"], "deny")

    def test_write_allowed_only_for_exact_change(self):
        gw, _ = make_gateway(APPROVED)
        result = gw.call("approve_expense", {"change_id": "CHG-1", "target": "EXP-1040"}, 1)
        self.assertEqual(result["items"][0]["status"], "simulated")
        with self.assertRaises(ToolDenied):
            gw.call("approve_expense", {"change_id": "CHG-1", "target": "EXP-1041"}, 2)
        with self.assertRaises(ToolDenied):
            gw.call("create_task", {"change_id": "CHG-1", "target": "EXP-1040"}, 3)
        with self.assertRaises(ToolDenied):
            gw.call("approve_expense", {"change_id": "CHG-9", "target": "EXP-1040"}, 4)

    def test_unknown_tool_denied(self):
        gw, _ = make_gateway()
        with self.assertRaises(ToolDenied):
            gw.call("delete_everything", {}, 1)

    def test_bad_arguments_rejected_before_policy(self):
        gw, audit = make_gateway()
        with self.assertRaises(ContractError):
            gw.call("sales_summary", {"days": 0}, 1)
        self.assertEqual(audit.events[-1]["event"], "schema_rejected")

    def test_unknown_expense_is_a_failure(self):
        gw, _ = make_gateway({"CHG-2": ("approve_expense", "EXP-9999")})
        with self.assertRaises(ToolFailure):
            gw.call("approve_expense", {"change_id": "CHG-2", "target": "EXP-9999"}, 1)

    def test_repeat_call_is_replayed_not_rerun(self):
        gw, audit = make_gateway()
        first = gw.call("sales_summary", {"days": 7}, 1)
        second = gw.call("sales_summary", {"days": 7}, 2)
        self.assertIs(first, second)
        statuses = [e["status"] for e in audit.events if e["event"] == "tool_call"]
        self.assertEqual(statuses, ["ok", "replayed"])

    def test_audit_chain_detects_edits(self):
        gw, audit = make_gateway()
        gw.call("inventory_reorder", {}, 1)
        self.assertTrue(verify(audit.entries))
        audit.entries[0]["body"]["step"] = 99
        self.assertFalse(verify(audit.entries))


if __name__ == "__main__":
    unittest.main()
