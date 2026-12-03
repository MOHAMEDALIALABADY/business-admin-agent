"""Bounded loop (handbook: multi-agent orchestration and bounded loops). The planner proposes, the gateway and policy
decide, and every step is audited. Two end states: "answered" (a report or an answer was produced) or "handoff"
(the reason is recorded for a person)."""
import time
from dataclasses import asdict, dataclass

from .contracts import WRITE_TOOLS, ContractError, validate_proposal
from .gateway import ToolDenied, ToolFailure
from .report import TITLES, block, write_block

REPORT_TOOL = "management_report"


@dataclass
class Limits:
    max_steps: int = 12
    max_tool_calls: int = 10
    timeout_s: float = 120.0
    max_stalls: int = 2


@dataclass
class Result:
    status: str
    reason: str
    summary: str
    denied: list
    failed: list
    steps: int


def _summary(state):
    if state["report"]:
        parts = [state["report"]["summary"]]
    else:
        parts = [block(TITLES[tool], result) for tool, result in state["answers"]]
    if state["writes"]:
        parts.append(write_block(state["writes"]))
    return "\n".join(parts)


def run(question, planner, gateway, audit, limits=Limits(), clock=time.monotonic):
    started = clock()
    state = {"question": question, "attempted": [], "completed": [], "denied": [], "failed": [], "report": None,
             "answers": [], "writes": []}
    stalls = tool_calls = 0
    audit.record("run_start", question=question, planner=planner.name, limits=asdict(limits))

    def finish(status, reason, steps):
        audit.record("run_end", status=status, reason=reason, steps=steps)
        return Result(status, reason, _summary(state), state["denied"], state["failed"], steps)

    for step in range(1, limits.max_steps + 1):
        if clock() - started > limits.timeout_s:
            return finish("handoff", "time limit reached", step - 1)
        try:
            proposal = validate_proposal(planner.propose(state))
        except ContractError as err:
            audit.record("proposal_rejected", step, reason=str(err))
            stalls += 1
            if stalls >= limits.max_stalls:
                return finish("handoff", "no usable proposals from the planner", step)
            continue
        audit.record("proposal", step, action=proposal["action"], tool=proposal.get("tool"))
        if proposal["action"] == "finish":
            if state["report"] or state["answers"] or state["writes"]:
                return finish("answered", "output produced", step)
            return finish("handoff", "nothing was produced", step)
        if tool_calls >= limits.max_tool_calls:
            return finish("handoff", "tool-call budget used up", step)
        tool_calls += 1
        tool = proposal["tool"]
        state["attempted"].append(tool)
        try:
            result = gateway.call(tool, proposal["args"], step)
        except ToolDenied:
            state["denied"].append(tool)
            continue
        except (ContractError, ToolFailure):
            state["failed"].append(tool)
            continue
        state["completed"].append(tool)
        if tool == REPORT_TOOL:
            state["report"] = result
        elif tool in WRITE_TOOLS:
            state["writes"].append((tool, result))
        else:
            state["answers"].append((tool, result))
    return finish("handoff", "step limit reached", limits.max_steps)
