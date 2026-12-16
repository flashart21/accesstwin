"""Command line.

  python -m accesstwin URL --task "Create an account" --success "Welcome"   # one task you choose
  python -m accesstwin URL --discover 3                                     # let AccessTwin find 3 tasks
  add --offline to use rule-based visitors (no API key)
"""

import argparse

from . import replay, report, runner
from .personas import ALL


def main():
    ap = argparse.ArgumentParser(description="Test a website with virtual visitors who have disabilities.")
    ap.add_argument("url")
    ap.add_argument("--task", default="", help='What the visitors should do, e.g. "Create an account"')
    ap.add_argument("--success", default="", help="Text that appears when the task is done, e.g. Welcome")
    ap.add_argument("--discover", type=int, default=0, metavar="N", help="Find N tasks automatically")
    ap.add_argument("--visitors", default=",".join(ALL), help="Comma list: " + ",".join(ALL))
    ap.add_argument("--replay", metavar="DIR", default="", help="Save a GIF replay of each visit in DIR")
    ap.add_argument("--offline", action="store_true", help="Rule-based visitors, no API key needed")
    args = ap.parse_args()
    brain = "offline" if args.offline else "claude"
    visitors = args.visitors.split(",")

    def show(persona, step):
        print(f"  {persona.emoji} {persona.name} {step.number}. {step.action_text} -> {step.outcome}")

    def save(goal, visits):
        if not args.replay:
            return
        for v in visits:
            path = f"{args.replay}/{replay.slug(goal)}-{v.persona.key}.gif"
            replay.make_gif(v, goal, path)
            print(f"  replay saved: {path}")

    if args.discover or not args.task:
        tasks = runner.discover_tasks(args.url, args.discover or 3, brain)
        print("Tasks found:", *[f"  - {t.goal}  ({t.why})" for t in tasks], sep="\n")
        results = runner.run_tasks(args.url, tasks, visitors, brain, on_step=show)
        for goal, visits in results.items():
            print()
            print(report.as_markdown(args.url, goal, visits))
            save(goal, visits)
        return
    visits = runner.run_all(args.url, args.task, visitors, brain, args.success, on_step=show)
    print()
    print(report.as_markdown(args.url, args.task, visits))
    save(args.task, visits)


if __name__ == "__main__":
    main()
