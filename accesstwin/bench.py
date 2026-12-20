"""Benchmark: is AccessTwin right? Runs cases whose correct answer is known in advance and measures
how often the verdict is right.

  python -m accesstwin.bench                 # all cases, 2 runs each, Claude visitors
  python -m accesstwin.bench --runs 3 --only brokenbank,govuk
  python -m accesstwin.bench --offline       # rule-based visitors (only the local cases make sense)

Two numbers matter most:
  false successes  a visitor "succeeded" where the site really blocks them (the worst error: it hides a barrier)
  false blocks     a visitor "got stuck" on a page known to work for them
"""

import argparse
import json
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__, runner
from .personas import ALL

EVERYONE = list(ALL)
NETWORK = re.compile(r"APIConnection|APITimeout|Cannot open|did not answer|Overloaded|RateLimit", re.I)


@dataclass
class Case:
    key: str
    url: str  # {local} is replaced by the BrokenBank address
    task: str
    expect: dict  # persona -> "success" | "blocked" | "any"
    success: str = ""
    why: str = ""
    rules: dict = field(default_factory=dict)  # persona -> rule that must explain the block
    visitors: tuple = ()  # only these visitors (default: everyone)


def _all(value):
    return {k: value for k in EVERYONE}


CASES = [
    Case("brokenbank-broken", "{local}/broken", "Create an account", _all("blocked"), "Welcome",
         "Each visitor meets one trap built for them.",
         {"fatima": "keyboard-unreachable", "jean": "pale-text", "karim": "small-target", "lina": "cryptic-error"}),
    Case("brokenbank-fixed", "{local}/fixed", "Create an account", _all("success"), "Welcome",
         "The same form with the four traps fixed."),
    Case("govuk-passport", "https://www.gov.uk/renew-adult-passport", "Find out how much it costs to renew a passport",
         _all("success"), why="GOV.UK is a reference for accessible public services."),
    Case("govuk-holiday", "https://www.gov.uk", "Find the dates of the next UK bank holidays",
         _all("success"), why="GOV.UK home page, one search or one link away."),
    Case("canada-passport", "https://www.canada.ca/en.html", "Find how to apply for a Canadian passport",
         _all("success"), why="Government of Canada, built to WCAG 2.1 AA."),
    Case("w3c-wcag", "https://www.w3.org/WAI/", "Find the WCAG quick reference page",
         _all("success"), why="The W3C Web Accessibility Initiative site."),
    Case("w3c-bad-after", "https://www.w3.org/WAI/demos/bad/after/home.html",
         "Find the ticket prices on the tickets page", _all("success"),
         why="W3C's official demo: the ACCESSIBLE version of the site."),
    Case("w3c-bad-before", "https://www.w3.org/WAI/demos/bad/before/home.html",
         "Find the ticket prices on the tickets page", _all("any"),
         why="W3C's official demo: the INACCESSIBLE version. Not scored per visitor; compared with 'after'."),
    # The survey form of the same demo. Only Fatima's answer was checked by hand: the 'before' text fields
    # have no label at all, a screen reader announces "edit text" for each of them.
    Case("w3c-survey-before", "https://www.w3.org/WAI/demos/bad/before/survey.html",
         "Answer the city parks survey and send it", {"fatima": "blocked"},
         why="W3C demo, INACCESSIBLE survey: unlabeled fields.", rules={"fatima": "label"}, visitors=("fatima",)),
    Case("w3c-survey-after", "https://www.w3.org/WAI/demos/bad/after/survey.html",
         "Answer the city parks survey and send it", {"fatima": "success"},
         why="W3C demo, ACCESSIBLE survey (sending is stopped by safe mode).", visitors=("fatima",)),
]


def _start_brokenbank():
    from werkzeug.serving import make_server

    from demo_site.brokenbank import create_app

    server = make_server("127.0.0.1", 0, create_app())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def verdict(case, persona, visit):
    """(label, ok) where label is one of: correct, false-success, false-block, wrong-cause, refused, error, info"""
    want = case.expect.get(persona, "any")
    if visit.status == "refused":
        return "refused", None
    if visit.status == "error":
        return "error", False
    if want == "any":
        return "info", None
    got_success = visit.status == "success"
    if want == "success":
        return ("correct", True) if got_success else ("false-block", False)
    if got_success:
        return "false-success", False
    rule = case.rules.get(persona)
    if rule and visit.status != "stuck" and not any(i.rule == rule for i in visit.issues):
        return "wrong-cause", False
    if visit.status == "stuck":
        return "wrong-cause", False
    return "correct", True


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m accesstwin.bench")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--only", default="", help="Comma list of case keys (or parts of them)")
    ap.add_argument("--visitors", default=",".join(EVERYONE))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", default="bench-results")
    args = ap.parse_args(argv)
    brain = "offline" if args.offline else "claude"
    visitors = args.visitors.split(",")
    cases = [c for c in CASES if not args.only or any(o in c.key for o in args.only.split(","))]
    if args.offline:
        cases = [c for c in cases if "{local}" in c.url]

    server, local = _start_brokenbank()
    rows, started = [], time.time()
    print(f"AccessTwin {__version__} benchmark: {len(cases)} cases x {len(visitors)} visitors x {args.runs} runs")
    try:
        with runner.browser() as b:
            for case in cases:
                url = case.url.format(local=local)
                for run in range(1, args.runs + 1):
                    for p in [v for v in visitors if not case.visitors or v in case.visitors]:
                        v = runner.run_visit(b, url, case.task, p, brain, case.success, seed=run * 7)
                        if v.status == "error" and NETWORK.search(v.reason):  # the network, not the site
                            time.sleep(30)
                            v = runner.run_visit(b, url, case.task, p, brain, case.success, seed=run * 7)
                        label, ok = verdict(case, p, v)
                        rows.append({"case": case.key, "run": run, "visitor": p, "expected": case.expect.get(p),
                                     "status": v.status, "verdict": label, "steps": len(v.steps),
                                     "reason": v.reason[:300], "rules": sorted({i.rule for i in v.issues}),
                                     "tokens": v.usage, "final_url": v.final_url,
                                     "trail": [] if ok else [f"{s.number}. {s.thought} | {s.action_text} -> "
                                                             f"{s.outcome}"[:400] for s in v.steps]})
                        mark = {True: "OK  ", False: "FAIL", None: "--  "}[ok]
                        print(f"{mark} {case.key:18} run {run} {p:7} {v.status:12} {label:13} {v.reason[:70]}",
                              flush=True)
    finally:
        server.shutdown()

    summary = summarize(rows)
    summary["version"], summary["minutes"] = __version__, round((time.time() - started) / 60, 1)
    Path(args.out + ".json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    Path(args.out + ".md").write_text(as_markdown(summary, rows), encoding="utf-8")
    print()
    print(as_markdown(summary, rows))
    print(f"Saved {args.out}.json and {args.out}.md")


def summarize(rows):
    # A visit that failed because of the network or the API says nothing about AccessTwin's judgement:
    # it is counted apart (errors), not as a wrong verdict.
    scored = [r for r in rows if r["verdict"] not in ("info", "refused", "error")]
    count = lambda v: sum(r["verdict"] == v for r in scored)
    stable = {}
    for r in (r for r in rows if r["verdict"] != "error"):
        stable.setdefault((r["case"], r["visitor"]), set()).add(r["status"])
    tokens_in = sum(r["tokens"].get("input_tokens", 0) for r in rows)
    tokens_out = sum(r["tokens"].get("output_tokens", 0) for r in rows)
    return {
        "scored_visits": len(scored), "correct": count("correct"),
        "accuracy": round(count("correct") / len(scored), 3) if scored else None,
        "false_success": count("false-success"), "false_block": count("false-block"),
        "wrong_cause": count("wrong-cause"), "errors": sum(r["verdict"] == "error" for r in rows),
        "refused": sum(r["verdict"] == "refused" for r in rows),
        "same_verdict_every_run": round(sum(len(s) == 1 for s in stable.values()) / len(stable), 3) if stable else None,
        "tokens_in": tokens_in, "tokens_out": tokens_out,
    }


def as_markdown(summary, rows):
    s = summary
    lines = [f"# AccessTwin benchmark (version {s.get('version', '')})", "",
             f"- Visits scored: **{s['scored_visits']}**, correct verdicts: **{s['correct']}** "
             f"(**{(s['accuracy'] or 0):.0%}**)",
             f"- False successes (a barrier hidden): **{s['false_success']}**",
             f"- False blocks (stuck on a page that works): **{s['false_block']}**",
             f"- Blocked for the wrong reason: {s['wrong_cause']} · errors (network/API, not scored): {s['errors']} · "
             f"refused by the site: {s['refused']}",
             f"- Same verdict on every run: {(s['same_verdict_every_run'] or 0):.0%}",
             f"- Tokens: {s['tokens_in']} in, {s['tokens_out']} out", "",
             "| Case | Visitor | Expected | Runs (status) | Verdicts |", "|---|---|---|---|---|"]
    groups = {}
    for r in rows:
        groups.setdefault((r["case"], r["visitor"]), []).append(r)
    for (case, visitor), rs in groups.items():
        lines.append(f"| {case} | {visitor} | {rs[0]['expected']} | {', '.join(r['status'] for r in rs)} | "
                     f"{', '.join(r['verdict'] for r in rs)} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
