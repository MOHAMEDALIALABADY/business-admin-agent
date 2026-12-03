"""Markdown report renderer. Input is the results of the read tools. The output names the data source, so a sample
run is never mistaken for real figures."""

TITLES = {
    "sales_summary": "Sales", "budget_variance": "Budget variance", "receivables_ageing": "Receivables ageing",
    "project_status": "Project status", "hr_summary": "Headcount and leave", "inventory_reorder": "Inventory reorder",
}
SAMPLE_NOTE = "Note: these are invented sample figures, not your company's data. No accounting system was read."


def _cell(value):
    if isinstance(value, float):
        text = f"{value:,.2f}"
    elif isinstance(value, int) and not isinstance(value, bool):
        text = f"{value:,}"
    else:
        text = str(value)
    return text.replace("|", "/").replace("\n", " ")


def table(rows):
    if not rows:
        return ["None."]
    cols = []
    for row in rows:
        cols += [key for key in row if key not in cols]
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    lines += ["| " + " | ".join(_cell(row.get(col, "")) for col in cols) + " |" for row in rows]
    return lines


def block(title, result):
    return "\n".join([f"## {title}", "", result["summary"], "", *table(result["items"]), ""])


def render(sections, label, as_of, sample):
    lines = ["# Weekly management report", "", f"As of {as_of}. Data: {label}.", ""]
    for name, title in TITLES.items():
        if name in sections:
            lines.append(block(title, sections[name]))
    if sample:
        lines.append(SAMPLE_NOTE)
    return "\n".join(lines).rstrip() + "\n"


def write_block(writes):
    """Approved changes, each with its simulated status. Nothing is changed in any system."""
    lines = ["## Approved changes (simulated)", ""]
    for tool, result in writes:
        item = result["items"][0]
        lines.append(f"- {tool} for {item['target']}: {item['status']}, {item['note']}.")
    return "\n".join(lines) + "\n"
