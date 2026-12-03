"""Offline planner: deterministic rules that turn a question into an ordered tool plan. It only proposes; the loop
and the gateway decide. English and Arabic keywords are both recognised."""
from .contracts import WRITE_TOOLS

INTENTS = [
    (("sales", "revenue", "مبيعات", "إيراد", "ايراد"), "sales_summary"),
    (("budget", "variance", "expense", "spend", "ميزاني", "مصروف", "انحراف"), "budget_variance"),
    (("invoice", "receivable", "ageing", "aging", "overdue", "collect", "فاتور", "مستحق", "ذمم", "تحصيل", "متأخر"),
     "receivables_ageing"),
    (("project", "task", "milestone", "مشروع", "مشاري", "مهام", "مهمة"), "project_status"),
    (("headcount", "leave", "staff", "employee", "إجاز", "موظف", "موظفين"), "hr_summary"),
    (("inventory", "stock", "reorder", "مخزون", "مخزن", "إعادة الطلب", "اعادة الطلب"), "inventory_reorder"),
]
REPORT_WORDS = ("report", "weekly", "management report", "تقرير", "أسبوع", "اسبوع")
FULL_WORDS = ("full", "everything", "all areas", "كامل", "شامل", "كل شيء")


class OfflinePlanner:
    name = "offline-rules"

    def __init__(self, question, params=None):
        self.question = question
        self.params = dict(params or {})
        self.plan = self._build_plan(question.lower())
        self.cursor = 0

    def _build_plan(self, text):
        if any(word in text for word in FULL_WORDS) or any(word in text for word in REPORT_WORDS):
            tools = ["management_report"]
        else:
            tools = []
            for words, tool in INTENTS:
                if any(word in text for word in words) and tool not in tools:
                    tools.append(tool)
            if not tools:
                tools = ["management_report"]
        if "apply" in self.params:
            tools.append(self.params["apply"][1])
        return tools

    def _args(self, tool):
        params = self.params
        if tool in ("sales_summary", "management_report"):
            return {"days": params.get("days", 7)}
        if tool == "budget_variance":
            return {"threshold_pct": params.get("threshold_pct", 10)}
        if tool == "hr_summary":
            return {"leave_days": params.get("leave_days", 30)}
        if tool == "project_status":
            return {"project": params["project"]} if "project" in params else {}
        if tool in WRITE_TOOLS:
            change_id, _, target = params["apply"]
            return {"change_id": change_id, "target": target}
        return {}

    def propose(self, state):
        if self.cursor >= len(self.plan):
            return {"action": "finish"}
        tool = self.plan[self.cursor]
        self.cursor += 1
        return {"action": "tool", "tool": tool, "args": self._args(tool)}
