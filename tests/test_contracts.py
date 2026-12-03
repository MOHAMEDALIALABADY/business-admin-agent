import unittest

from business_admin_agent.contracts import TOOLS, WRITE_TOOLS, ContractError, validate, validate_proposal


class ContractTests(unittest.TestCase):
    def test_write_tools_are_exactly_the_three_approval_tools(self):
        self.assertEqual(WRITE_TOOLS, {"approve_expense", "draft_payment_reminder", "create_task"})
        self.assertTrue(all(not TOOLS[name].read_only for name in WRITE_TOOLS))

    def test_int_bounds_and_bool_rejected(self):
        schema = TOOLS["sales_summary"].schema
        self.assertEqual(validate({"days": 7}, schema), {"days": 7})
        for bad in ({"days": 0}, {"days": 367}, {"days": True}, {"days": "7"}):
            with self.assertRaises(ContractError):
                validate(bad, schema)

    def test_unknown_and_missing_fields(self):
        with self.assertRaises(ContractError):
            validate({"days": 7, "extra": 1}, TOOLS["sales_summary"].schema)
        with self.assertRaises(ContractError):
            validate({"change_id": "CHG-1"}, TOOLS["approve_expense"].schema)

    def test_string_length_rules(self):
        with self.assertRaises(ContractError):
            validate({"change_id": "ab", "target": "EXP-1"}, TOOLS["approve_expense"].schema)
        with self.assertRaises(ContractError):
            validate({"change_id": "CHG-1", "target": ""}, TOOLS["approve_expense"].schema)

    def test_proposals_accept_only_known_shapes(self):
        self.assertEqual(validate_proposal({"action": "finish"}), {"action": "finish"})
        validate_proposal({"action": "tool", "tool": "sales_summary", "args": {}})
        for bad in ({"action": "tool", "tool": "x"}, {"action": "finish", "tool": "x"}, {"action": "run"},
                    "text", {"action": "tool", "tool": "x", "args": [], }):
            with self.assertRaises(ContractError):
                validate_proposal(bad)


if __name__ == "__main__":
    unittest.main()
