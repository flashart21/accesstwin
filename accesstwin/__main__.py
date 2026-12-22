"""Command line.

  accesstwin URL --task "Create an account" --success "Welcome"   # one task you choose
  accesstwin URL --discover 3                                     # let AccessTwin find 3 tasks
  add --offline to use rule-based visitors (no API key)
  add --html report.html --replay reports to save the results
  add --min-score 0.75 to fail (exit code 1) when fewer journeys succeed, e.g. in CI
"""

import argparse
import sys
from pathlib import Path

from . import __version__, html_report, replay, report, runner
from .personas import ALL


def parse(argv=None):
    ap = argparse.ArgumentParser(prog="accesstwin",
                                 description="Test a website with virtual visitors who have disabilities.")
    ap.add_argument("url")
    ap.add_argument("--task", default="", help='What the visitors should do, e.g. "Create an account"')
    ap.add_argument("--success", default="", help="Text that appears when the task is done, e.g. Welcome")
    ap.add_argument("--discover", type=int, default=0, metavar="N", help="Find N tasks automatically")
    ap.add_argument("--visitors", default=",".join(ALL), help="Comma list: " + ",".join(ALL))
    ap.add_argument("--offline", action="store_true", help="Rule-based visitors, no API key needed")
    ap.add_argument("--html", metavar="FILE", default="", help="Save a self-contained HTML report")
    ap.add_argument("--markdown", metavar="FILE", default="", help="Save the Markdown report")
    ap.add_argument("--replay", metavar="DIR", default="", help="Save a GIF replay of each visit in DIR")
    ap.add_argument("--sequential", action="store_true",
                    help="Run the visitors one after the other instead of side by side")
    ap.add_argument("--min-score", type=float, default=None, metavar="X",
                    help="Exit with code 1 if the share of journeys completed is below X (0 to 1)")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    print(f"AccessTwin {__version__}", flush=True)
    brain = "offline" if args.offline else "claude"
    visitors = args.visitors.split(",")

    def show(persona, step):
        print(f"  {persona.emoji} {persona.name} {step.number}. {step.action_text} -> {step.outcome}", flush=True)

    if args.discover or not args.task:
        tasks = runner.discover_tasks(args.url, args.discover or 3, brain)
        print("Tasks found:", *[f"  - {t.goal}  ({t.why})" for t in tasks], sep="\n")
        results = runner.run_tasks(args.url, tasks, visitors, brain, on_step=show, parallel=not args.sequential)
    else:
        results = {args.task: runner.run_all(args.url, args.task, visitors, brain, args.success, on_step=show,
                                                parallel=not args.sequential)}

    markdown = "\n\n".join(report.as_markdown(args.url, goal, visits) for goal, visits in results.items())
    print()
    print(markdown)
    if args.markdown:
        _write(args.markdown, markdown)
    if args.html:
        _write(args.html, html_report.as_html(args.url, results))
    if args.replay:
        for goal, visits in results.items():
            for v in visits:
                path = Path(args.replay) / f"{replay.slug(goal)}-{v.persona.key}.gif"
                replay.make_gif(v, goal, path)
                print(f"Replay saved: {path}")

    done = sum(report.score(vs)[0] for vs in results.values())
    total = sum(report.score(vs)[1] for vs in results.values()) or 1
    print(f"\nJourneys completed: {done}/{total}")
    if args.min_score is not None and done / total < args.min_score:
        print(f"FAILED: {done / total:.0%} is below the minimum of {args.min_score:.0%}")
        return 1
    return 0


def _write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")
    print(f"Saved: {path}")


if __name__ == "__main__":
    sys.exit(main())
