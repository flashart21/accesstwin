"""One self-contained HTML file: the score, each visitor's replay, what blocked them and how to fix it.

Everything (styles, replays) is inside the file, so it can be attached to an email, a ticket or a CI run.
"""

import base64
from datetime import date
from html import escape

from . import __version__, replay
from .report import LABEL, main_issues, score, steps_text

def _font():
    """Figtree, embedded so the downloaded report looks the same offline."""
    import base64
    from pathlib import Path
    f = Path(__file__).resolve().parent.parent / "static" / "fonts" / "figtree.woff2"
    if not f.exists():
        return ""
    data = base64.b64encode(f.read_bytes()).decode()
    return ('@font-face{font-family:"Figtree";font-weight:300 900;'
            f'src:url(data:font/woff2;base64,{data}) format("woff2")}}')


STYLE = _font() + """
body{font-family:"Figtree",Arial,sans-serif;margin:0;background:#e8f0ec;color:#16302a;font-size:18px;line-height:1.5}
header{padding:56px 48px 8px;max-width:1440px;margin:0 auto;box-sizing:border-box}
header h1{margin:0 0 10px;font-size:52px;font-weight:700;line-height:1.05;letter-spacing:-.035em}
header p{margin:2px 0;color:#4d6660}
.big{font-size:64px;font-weight:700;letter-spacing:-.03em}
.good{color:#1d5c4c} .bad{color:#b4513a}
main{max-width:1440px;margin:0 auto;padding:12px 48px 60px;box-sizing:border-box}
h2{margin:36px 0 14px;font-size:28px;letter-spacing:-.02em}
table{width:100%;border-collapse:separate;border-spacing:0;margin:8px 0 18px;background:#fff;border-radius:26px;
padding:14px 28px;box-sizing:border-box}
th{text-align:left;font-size:15px;font-weight:600;color:#4d6660;padding:12px;border-bottom:1px solid #e3ebe7}
td{padding:16px 12px;border-bottom:1px solid #e3ebe7;vertical-align:top}
tr:last-child td{border-bottom:0}
.muted{color:#4d6660;font-size:15px}
.ok{color:#1d5c4c;font-weight:700} .ko{color:#b4513a;font-weight:700}
details{background:#fff;border-radius:26px;padding:18px 28px;margin:12px 0}
summary{cursor:pointer;font-weight:600}
img.replay{max-width:720px;width:100%;border-radius:18px;margin-top:12px}
code{display:block;white-space:pre-wrap;background:#e8f0ec;color:#16302a;padding:10px 14px;border-radius:14px;
font-family:ui-monospace,Menlo,monospace;font-size:15px;margin-top:8px}
ol{padding-left:22px} li{margin:4px 0}
footer{color:#4d6660;font-size:15px;margin-top:40px}
"""


def _row(v):
    issues = main_issues(v)
    ok = v.status == "success"
    cls = "ok" if ok else "muted" if v.status == "refused" else "ko"
    what = escape(v.reason)
    wcag = "<br>".join(escape(i.wcag) for i, _ in issues) or "–"
    fix = "".join(f"{escape(i.fix)}<code>{escape(i.snippet)}</code>" for i, _ in issues) or "–"
    return (f'<tr><td><b>{escape(v.persona.name)}</b><div class="muted">{escape(v.persona.summary)}</div></td>'
            f'<td><span class="{cls}">{escape(LABEL.get(v.status, v.status))}</span><br>{what}</td>'
            f"<td>{wcag}</td><td>{fix}</td></tr>")


def _details(v, goal):
    p = v.persona
    rows = [f"<details><summary>{escape(p.name)}: replay and every step ({steps_text(v)})</summary>"]
    if v.steps:
        gif = base64.b64encode(replay.make_gif(v, goal)).decode()
        rows.append(f'<img class="replay" alt="Replay of {escape(p.name)}\'s visit" src="data:image/gif;base64,{gif}">')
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
            f'<p><span class="big {"good" if done == total else "bad"}">{done} of {total}</span> '
            "journeys completed by the simulated visitors</p></header><main>"]
    for goal, visits in results.items():
        ok, n = score(visits)
        body.append(f"<h2>{escape(goal)}: {ok} of {n} visitors completed the task</h2>")
        body.append("<table><tr><th>Visitor</th><th>What stopped them</th><th>WCAG 2.2</th><th>Fix</th></tr>"
                    + "".join(_row(v) for v in visits) + "</table>")
        body.extend(_details(v, goal) for v in visits)
    body.append(f"<footer>AccessTwin {__version__}: simulated visitors with disabilities test the site in a real browser. "
                "A visitor who gets stuck is a strong signal, not a legal audit: confirm with real users.</footer>")
    body.append("</main>")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>AccessTwin report</title>'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{STYLE}</style></head>'
            f'<body>{"".join(body)}</body></html>')
