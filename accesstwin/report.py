"""Turns the visits into a simple report: who succeeded, who got stuck where, and how to fix it."""

from .audit import RELEVANT

SAME_AS = {"color-contrast": "pale-text", "target-size": "small-target"}

LABEL = {"success": "✅ Succeeded", "blocked": "❌ Blocked", "out_of_steps": "⚠️ Ran out of steps", "error": "⚠️ Error",
         "refused": "🚫 Site refused the test browser", "stuck": "❔ Stuck, cause unclear"}


def score(visits):
    """(succeeded, counted). A journey the website refused to the test browser is not counted."""
    counted = [v for v in visits if v.status != "refused"]
    return sum(v.status == "success" for v in counted), len(counted)


def steps_text(visit):
    n = len(visit.steps)
    return f"{n} step" + ("" if n == 1 else "s")


def main_issues(visit, limit=3):
    """The problems that blocked this visitor, one per rule, with how many places have it."""
    rel = RELEVANT.get(visit.persona.key, set())
    own = {i.rule for i in visit.issues}
    groups = {}
    for issue in visit.issues:
        if SAME_AS.get(issue.rule) in own:  # axe found the same problem as AccessTwin: show it once
            continue
        if issue.rule in rel:
            groups.setdefault(issue.rule, []).append(issue)
    return [(items[0], len(items)) for items in groups.values()][:limit]


def as_markdown(url, task, visits):
    ok, total = score(visits)
    lines = [f"# AccessTwin report", f"**Site:** {url}  ", f"**Task:** {task}  ",
             f"**Score:** {ok}/{total} visitors succeeded", ""]
    for v in visits:
        p = v.persona
        lines.append(f"## {p.emoji} {p.name} ({p.summary}): {LABEL.get(v.status, v.status)}")
        lines.append(f"{len(v.steps)} steps. {v.reason}")
        for issue, count in main_issues(v):
            where = f" ({count} places)" if count > 1 else ""
            lines.append(f"- **{issue.title}**{where} (WCAG {issue.wcag})  \n  Fix: {issue.fix}  \n  `{issue.snippet}`")
        lines.append("")
    return "\n".join(lines)
