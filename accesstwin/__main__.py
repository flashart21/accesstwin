"""Command line: python -m accesstwin URL --task "Create an account" --success "Welcome" [--offline]"""

import argparse

from . import report, runner
from .personas import ALL


def main():
    ap = argparse.ArgumentParser(description="Test a website with virtual visitors who have disabilities.")
    ap.add_argument("url")
    ap.add_argument("--task", default="Create an account")
    ap.add_argument("--success", default="", help="Text that appears when the task is done, e.g. Welcome")
    ap.add_argument("--visitors", default=",".join(ALL), help="Comma list: " + ",".join(ALL))
    ap.add_argument("--offline", action="store_true", help="Rule-based visitors, no API key needed")
    args = ap.parse_args()

    def show(persona, step):
        print(f"  {persona.emoji} {persona.name} {step.number}. {step.action_text} -> {step.outcome}")

    visits = runner.run_all(args.url, args.task, args.visitors.split(","), "offline" if args.offline else "claude",
                            args.success, on_step=show)
    print()
    print(report.as_markdown(args.url, args.task, visits))


if __name__ == "__main__":
    main()
