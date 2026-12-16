"""One self-contained HTML file: the score, each visitor's replay, what blocked them and how to fix it.

Everything (styles, replays) is inside the file, so it can be attached to an email, a ticket or a CI run.
"""

import base64
from datetime import date
from html import escape

from . import __version__, replay
from .report import LABEL, main_issues, score, steps_text

STYLE = """
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f4f6fb;color:#13203b}
header{background:#13203b;color:#fff;padding:28px 40px}
header h1{margin:0 0 6px;font-size:28px} header p{margin:2px 0;color:#c9d3e6}
.big{font-size:44px;font-weight:700;color:#f5a623}
main{max-width:1100px;margin:0 auto;padding:24px 40px 60px}
h2{margin-top:36px;border-bottom:2px solid #dfe5f1;padding-bottom:6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}
.card{background:#fff;border-radius:12px;padding:16px;box-shadow:0 1px 3px #0001}
.card h3{margin:0 0 4px} .muted{color:#5b6782;font-size:14px}
.ok{color:#137a3a;font-weight:700} .ko{color:#c62828;font-weight:700}
details{background:#fff;border-radius:12px;padding:12px 16px;margin:12px 0;box-shadow:0 1px 3px #0001}
summary{cursor:pointer;font-weight:600}
img.replay{max-width:100%;border-radius:8px;margin-top:10px}
.issue{border-left:4px solid #f5a623;padding:6px 12px;margin:10px 0;background:#fffaf0}
code{display:block;white-space:pre-wrap;background:#13203b;color:#e6ecf7;padding:8px;border-radius:6px;
font-size:13px;margin-top:6px}
ol{padding-left:22px} li{margin:4px 0}
footer{color:#5b6782;font-size:13px;margin-top:40px}
"""


def _visit(v, goal):
    p = v.persona
    ok = v.status == "success"
    parts = [f'<div class="card"><h3>{escape(p.emoji)} {escape(p.name)}</h3>',
             f'<div class="muted">{escape(p.summary)}</div>',
             f'<p class="{"ok" if ok else "muted" if v.status == "refused" else "ko"}">{escape(LABEL.get(v.status, v.status))}</p>',
             f"<p>{escape(v.reason)}</p>"]
    if v.steps:
        gif = base64.b64encode(replay.make_gif(v, goal)).decode()
        parts.append(f'<img class="replay" alt="Replay of {escape(p.name)}\'s visit" '
                     f'src="data:image/gif;base64,{gif}">')
    parts.append("</div>")
    return "".join(parts)


def _details(v):
    p = v.persona
    rows = [f"<details><summary>{escape(p.emoji)} {escape(p.name)}: {steps_text(v)}, "
            f"{escape(LABEL.get(v.status, v.status))}</summary>"]
    for issue, count in main_issues(v):
        where = f" ({count} places)" if count > 1 else ""
        rows.append(f'<div class="issue"><b>{escape(issue.title)}</b>{where} <span class="muted">WCAG '
                    f"{escape(issue.wcag)}</span><br>Fix: {escape(issue.fix)}<code>{escape(issue.snippet)}</code></div>")
    rows.append("<ol>")
    for s in v.steps:
        rows.append(f"<li><i>{escape(s.thought)}</i><br><span class='muted'>{escape(s.action_text)} → "
                    f"{escape(s.outcome)}</span></li>")
    rows.append("</ol></details>")
    return "".join(rows)


def as_html(url, results):
    """results: {task: [Visit, ...]} as returned by runner.run_tasks (or {task: run_all(...)})."""
    done = sum(score(vs)[0] for vs in results.values())
    total = sum(score(vs)[1] for vs in results.values())
    body = [f"<header><h1>AccessTwin report</h1><p>{escape(url)}</p><p>{date.today():%d %B %Y}</p>",
            f'<p><span class="big">{done} / {total}</span> journeys completed by the virtual visitors</p>'
            "</header><main>"]
    for goal, visits in results.items():
        ok, n = score(visits)
        body.append(f"<h2>Task: {escape(goal)} <span class='muted'>({ok}/{n} succeeded)</span></h2>")
        body.append('<div class="grid">' + "".join(_visit(v, goal) for v in visits) + "</div>")
        body.extend(_details(v) for v in visits)
    body.append(f"<footer>Made with AccessTwin {__version__}: AI visitors with disabilities test the site in a real browser. "
                "A visitor who gets stuck is a strong signal, not a legal audit: confirm with real users.</footer>")
    body.append("</main>")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>AccessTwin report</title>'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{STYLE}</style></head>'
            f'<body>{"".join(body)}</body></html>')
