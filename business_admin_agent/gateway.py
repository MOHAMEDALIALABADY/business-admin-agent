"""Tool gateway (handbook: agent loops, tools and gateways): registry check, schema check, policy, idempotent call, audit."""
import hashlib
import json

from .contracts import TOOLS, ContractError, validate
from .policy import decide


class ToolDenied(Exception):
    """The registry or the policy does not allow this call."""


class ToolFailure(Exception):
    """The tool ran and failed (bad data, unknown id, unreadable file)."""


def idempotency_key(tool, args):
    """Same tool and arguments give the same key, so a repeated call is replayed, not run again."""
    return hashlib.sha256(json.dumps([tool, args], sort_keys=True).encode("utf-8")).hexdigest()[:16]


class Gateway:
    def __init__(self, handlers, audit, approvals=None):
        self.handlers = handlers
        self.audit = audit
        self.approvals = dict(approvals or {})
        self.results = {}

    def call(self, tool, args, step):
        if tool not in TOOLS or tool not in self.handlers:
            self._deny(tool, step, "unknown tool")
        try:
            clean = validate(args, TOOLS[tool].schema)
        except ContractError as err:
            self.audit.record("schema_rejected", step, tool=tool, reason=str(err))
            raise
        decision = decide(tool, clean, self.approvals)
        self.audit.record("policy_decision", step, tool=tool, decision="allow" if decision.allowed else "deny",
                          reason=decision.reason)
        if not decision.allowed:
            raise ToolDenied(f"{tool}: {decision.reason}")
        key = idempotency_key(tool, clean)
        if key in self.results:
            self.audit.record("tool_call", step, tool=tool, key=key, status="replayed")
            return self.results[key]
        try:
            result = self.handlers[tool](clean)
        except ToolFailure as err:
            self.audit.record("tool_call", step, tool=tool, key=key, status="error", reason=str(err)[:200])
            raise
        self.results[key] = result
        self.audit.record("tool_call", step, tool=tool, key=key, status="ok", items=len(result["items"]))
        return result

    def _deny(self, tool, step, reason):
        self.audit.record("policy_decision", step, tool=tool, decision="deny", reason=reason)
        raise ToolDenied(f"{tool}: {reason}")
