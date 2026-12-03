"""Permission policy (handbook: policy, permissions and delegated identity). Reads are allowed. A write needs an approval
the operator recorded for that exact change_id, tool and target. The model never supplies approvals."""
from dataclasses import dataclass

from .contracts import TOOLS


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def decide(tool, args, approvals):
    """approvals maps change_id to the (tool, target) pair the operator approved."""
    if TOOLS[tool].read_only:
        return Decision(True, "read-only tool")
    if approvals.get(args.get("change_id")) == (tool, args.get("target")):
        return Decision(True, "change approved by the operator")
    return Decision(False, "write needs an explicit operator approval for this change")
