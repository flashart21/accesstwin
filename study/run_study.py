"""Real-website study: the four visitors try one 'find information' task on public websites.

  python study/run_study.py                 # every site (about 30 minutes)
  python study/run_study.py gov.uk um6p     # only these sites

For each site it saves <key>.md and <key>.html (the full report with replays: heavy, not committed)
and records the result in results.json, which STUDY.md summarises.
"""

import json
import sys
import time
from pathlib import Path

from accesstwin import html_report, report, runner
from accesstwin.audit import RELEVANT
from accesstwin.personas import ALL

HERE = Path(__file__).parent

SITES = [
    ("gov.uk", "https://www.gov.uk", "Find out how old you must be to apply for a provisional driving licence"),
    ("canada.ca", "https://www.canada.ca/en.html", "Find out how to apply for Employment Insurance benefits"),
    ("ontario.ca", "https://www.ontario.ca", "Find how to renew a driver's licence in Ontario"),
    ("toronto.ca", "https://www.toronto.ca", "Find the garbage and recycling collection schedule"),
    ("w3.org-wai", "https://www.w3.org/WAI/", "Find what is new in WCAG 2.2"),
    ("a11yproject", "https://www.a11yproject.com", "Find the accessibility checklist"),
    ("cnss.ma", "https://www.cnss.ma", "Find the CNSS customer service phone number"),
    ("um6p.ma", "https://um6p.ma", "Find how to apply to study at UM6P"),
]


def visit_line(v):
    barriers = sorted({i.rule for i in v.issues if i.rule in RELEVANT.get(v.persona.key, set())})
    return {"visitor": v.persona.key, "status": v.status, "steps": len(v.steps), "reason": v.reason[:400],
            "barriers": barriers, "final_url": v.final_url, "tokens": v.usage}


def main(only):
    out = HERE / "results.json"
    results = json.loads(out.read_text()) if out.exists() else {}
    with runner.browser() as b:
        for key, url, task in SITES:
            if only and not any(o in key for o in only):
                continue
            started = time.time()
            print(f"== {key}: {task}", flush=True)
            visits = []
            for p in ALL:
                v = runner.run_visit(b, url, task, p)
                print(f"   {p:7} {v.status:12} {len(v.steps):2} steps  {v.reason[:110]}", flush=True)
                visits.append(v)
            (HERE / f"{key}.md").write_text(report.as_markdown(url, task, visits), encoding="utf-8")
            (HERE / f"{key}.html").write_text(html_report.as_html(url, {task: visits}), encoding="utf-8")
            ok, total = report.score(visits)
            results[key] = {"url": url, "task": task, "score": f"{ok}/{total}",
                            "minutes": round((time.time() - started) / 60, 1),
                            "visits": [visit_line(v) for v in visits]}
            out.write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
