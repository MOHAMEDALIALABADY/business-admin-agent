# Business Administration Agent

A small agentic system for back-office work: sales, budget variance, receivables, project status, headcount and leave,
inventory reorder points, and a weekly management report. It reads by default. A change (approve an expense, draft a
payment reminder, create a task) runs only when the operator approves that exact change.

It runs offline on invented sample data. It does not connect to any accounting, payroll or task system.

```bash
python3 -m unittest                                   # 37 tests
python3 -m business_admin_agent "weekly report"       # sample data
python3 -m business_admin_agent "overdue invoices"
python3 -m business_admin_agent "sales" --days 30
python3 -m business_admin_agent "approve expense" --apply CHG-1 approve_expense EXP-1040 \
        --approve CHG-1 approve_expense EXP-1040 --audit run.jsonl
python3 -m business_admin_agent "sales" --source csv --data-dir ./my-exports --as-of 2026-11-30
```

Options: `--as-of`, `--currency`, `--days`, `--threshold-pct`, `--leave-days`, `--project`, `--audit`.

### Your CSV files

`--source csv --data-dir FOLDER` reads one file per table. A missing file is treated as empty and listed in the output.
A missing column or a bad number or date stops the run and names the file and line.

| File | Required columns |
| --- | --- |
| sales.csv | date, region, product, amount, units |
| expenses.csv | id, date, category, department, amount, status |
| budget.csv | department, category, budget, actual |
| invoices.csv | id, customer, issued, due, amount, paid |
| tasks.csv | id, title, project, owner, status, due |
| staff.csv | name, department, status |
| leave.csv | name, type, from, to, days, status |
| inventory.csv | sku, item, on_hand, reorder_point, reorder_qty, lead_time_days, unit_cost |

### Architecture

| Concern | Where | Handbook chapter |
| --- | --- | --- |
| Planes: planner, gateway, tools, data, audit | `loop.py`, `gateway.py`, `tools.py`, `adapter.py`, `audit.py` | Ch.4 reference architecture and plane contracts |
| State and idempotent replay of repeated calls | `gateway.py` (`idempotency_key`) | Ch.5 state, idempotency and effects |
| Typed tool arguments and proposals | `contracts.py` | Ch.11 structured output and tool contracts |
| Data the agent may see, fixed tables only | `adapter.py`, `sample_company.json` | Ch.14 context and governed memory |
| Planner proposes, gateway calls tools | `planner.py`, `gateway.py` | Ch.16 agent loops, tools and gateways |
| Step, tool-call, time and stall limits | `loop.py` (`Limits`) | Ch.17 orchestration and bounded loops |
| Read by default, approval for exact writes | `policy.py`, `contracts.py` (`WRITE_TOOLS`) | Ch.19 policy, permissions and delegated identity |
| Hash-chained audit trail and checks | `audit.py` | Ch.21 evaluation and observability |
| Back-office reports and approvals | `tools.py`, `report.py` | Ch.27 internal and back-office agent architectures |

Approval is keyed by change id, tool and target. The planner never supplies approvals. An approved change is simulated:
the output says "nothing was changed in any system".

### Not verified

- All figures come from invented sample data. They are not your company's numbers.
- No accounting, payroll, inventory or task system is connected. CSV files are the only real-data path, and they were
  tested only with small made-up files.
- Approved changes are simulated. The write path to a real system is not built.
- The planner uses keyword rules in English and Arabic. It is not a language model and covers only the listed words.
- No login, user roles or encryption at rest. The audit file is tamper-evident, not secret.

---

# بالعربية (ملخص)

وكيل ذكي لإدارة الأعمال: يعرض المبيعات والميزانية والمستحقات والمشاريع والموظفين والإجازات والمخزون، وتقريراً إدارياً أسبوعياً.
يقرأ فقط افتراضياً، ولا يُنفَّذ أي تغيير (مثل اعتماد مصروف) إلا إذا وافق المشرف على ذلك التغيير بالتحديد.

البيانات المستخدمة افتراضية ومُختلقة، ولا يتصل الوكيل بأي نظام محاسبة أو رواتب حقيقي. وتغييرات الاعتماد تُحاكى فقط ولا تُطبَّق على أي نظام.
