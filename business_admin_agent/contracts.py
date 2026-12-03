"""Typed contracts for tool arguments and model proposals (handbook: structured output and tool contracts).
Mismatches are rejected before any call."""
from dataclasses import dataclass

TYPES = {"string": str, "int": int, "bool": bool}


class ContractError(ValueError):
    """Arguments or a proposal do not match the declared contract."""


def validate(value, schema):
    """Check a dict against {field: rule}. A rule may set type, required, min_len, max_len, min, max."""
    if not isinstance(value, dict):
        raise ContractError("arguments must be an object")
    unknown = set(value) - set(schema)
    if unknown:
        raise ContractError(f"unknown fields: {sorted(unknown)}")
    clean = {}
    for field, rule in schema.items():
        if field not in value:
            if rule.get("required"):
                raise ContractError(f"missing field: {field}")
            continue
        item = value[field]
        if type(item) is not TYPES[rule["type"]]:
            raise ContractError(f"{field} must be a {rule['type']}")
        if "min_len" in rule and len(item) < rule["min_len"]:
            raise ContractError(f"{field} is too short")
        if "max_len" in rule and len(item) > rule["max_len"]:
            raise ContractError(f"{field} is too long")
        if "min" in rule and item < rule["min"]:
            raise ContractError(f"{field} must be at least {rule['min']}")
        if "max" in rule and item > rule["max"]:
            raise ContractError(f"{field} must be at most {rule['max']}")
        clean[field] = item
    return clean


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    schema: dict
    read_only: bool = True


DAYS = {"type": "int", "min": 1, "max": 366}
CHANGE = {
    "change_id": {"type": "string", "required": True, "min_len": 3, "max_len": 64},
    "target": {"type": "string", "required": True, "min_len": 1, "max_len": 200},
}
TOOLS = {
    spec.name: spec for spec in [
        ToolSpec("sales_summary", "Sales and revenue for the last N days, by region.", {"days": DAYS}),
        ToolSpec("budget_variance", "Budget against actual by department and category. Flags lines over the threshold.",
                 {"threshold_pct": {"type": "int", "min": 0, "max": 100}}),
        ToolSpec("receivables_ageing", "Unpaid invoices grouped by how many days overdue.", {}),
        ToolSpec("project_status", "Task counts, overdue and blocked items per project.",
                 {"project": {"type": "string", "max_len": 120}}),
        ToolSpec("hr_summary", "Active headcount by department and leave in the next N days.",
                 {"leave_days": {"type": "int", "min": 1, "max": 120}}),
        ToolSpec("inventory_reorder", "Items at or below their reorder point.", {}),
        ToolSpec("management_report", "Weekly management report in markdown, built from the reads above.",
                 {"days": DAYS}),
        ToolSpec("approve_expense", "Approve one pending expense. Denied unless the operator approved this exact change.",
                 dict(CHANGE), read_only=False),
        ToolSpec("draft_payment_reminder", "Draft a payment reminder for one unpaid invoice. Nothing is sent. "
                 "Denied unless the operator approved this exact change.", dict(CHANGE), read_only=False),
        ToolSpec("create_task", "Create one task in the task tracker. Denied unless the operator approved this exact change.",
                 dict(CHANGE), read_only=False),
    ]
}
WRITE_TOOLS = frozenset(name for name, spec in TOOLS.items() if not spec.read_only)


def validate_proposal(proposal):
    """The planner may only propose one known tool call or a finish, with a well-formed body."""
    if not isinstance(proposal, dict):
        raise ContractError("proposal must be an object")
    action = proposal.get("action")
    if action == "tool":
        if (set(proposal) != {"action", "tool", "args"} or not isinstance(proposal["tool"], str)
                or not isinstance(proposal["args"], dict)):
            raise ContractError("a tool proposal needs exactly: action, tool, args")
    elif action == "finish":
        if set(proposal) != {"action"}:
            raise ContractError("a finish proposal takes no other fields")
    else:
        raise ContractError("action must be 'tool' or 'finish'")
    return proposal
