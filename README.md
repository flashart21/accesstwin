# ♿ AccessTwin

**Virtual visitors with disabilities test your website, before real people get stuck.**

Automated accessibility checkers read your code one page at a time. AccessTwin does something different: it sends
AI-driven visitors with real limits through a real browser, asks them to finish a task (sign up, pay, book…) and
shows **who got stuck, where, and how to fix it**.

| Visitor | Limits | Typical trap |
|---|---|---|
| 👁️ **Fatima**, blind | Keyboard only, perceives the page through the accessibility tree (what a screen reader announces) | Clickable `<div>` buttons, unnamed icons |
| 👴 **Jean**, 78, low vision | Sees a blurred page, cannot read low-contrast text | Pale labels and hints |
| ✋ **Karim**, hand tremor | Every click lands 5–11 px away from where he aims | Targets smaller than 24 × 24 px |
| 📖 **Lina**, dyslexia | Understands short, plain sentences only | Technical error messages |

## How it works

```
for each visitor:
    perceive  -> what THIS visitor can perceive (accessibility tree, blurred screenshot, visible text)
    decide    -> Claude role-plays the visitor and returns the next action as JSON
    act       -> Playwright performs it (keyboard only for Fatima, imprecise clicks for Karim…)
until the task succeeds, the visitor gives up, or the step limit is reached
then audit the page where they stopped (axe-core + AccessTwin checks) and suggest the fix
```

- **Browser:** Playwright (Python) + Chromium
- **Visitor brain:** Claude Haiku 5.5 through the Anthropic API (structured JSON output); an offline rule-based brain needs no key
- **Audit:** axe-core (`axe-playwright-python`), contrast and target-size checks and a plain-language check
- **Interface:** Streamlit · **Replays:** Pillow (animated GIF) · **Demo site:** Flask

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env          # then put your Anthropic API key in .env

python -m demo_site.brokenbank            # demo site on http://127.0.0.1:5001
python -m streamlit run app.py            # in a second terminal (same venv)
```

Command line:

```bash
python -m accesstwin https://example.org --discover 3          # AccessTwin finds 3 important tasks itself
python -m accesstwin http://127.0.0.1:5001/broken --task "Create an account" --success Welcome
python -m accesstwin http://127.0.0.1:5001/fixed  --success Welcome --offline   # no API key
python -m accesstwin http://127.0.0.1:5001/broken --task "Create an account" --success Welcome --replay reports
```

## Install as a tool

```bash
pip install "git+https://github.com/flashart21/accesstwin"
python -m playwright install chromium
accesstwin https://example.org --discover 2 --html report.html --replay reports
```

`--html` writes one self-contained page (score, replays, fixes) you can attach to a ticket.
`--min-score 0.75` makes the command fail when fewer than 75 % of the journeys succeed.

## In your CI (GitHub Action)

```yaml
- uses: flashart21/accesstwin@main
  with:
    url: https://staging.example.org/signup
    task: Create an account
    success: Welcome
    min-score: "1"            # every visitor must succeed, or the build fails
    anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
```

The HTML report and the replays are uploaded as the `accesstwin-report` artifact of the run.
This repository runs the action on its own BrokenBank demo in `.github/workflows/tests.yml`.

## Is it right? The benchmark

AccessTwin is only useful if its verdicts can be trusted, so it is measured on cases whose answer is known:
BrokenBank (broken and fixed), GOV.UK, Canada.ca, the W3C site and the W3C's own before/after demo.

```bash
python -m accesstwin.bench --runs 3      # writes bench-results.md and bench-results.json
```

It reports **false successes** (a barrier hidden: the worst error), **false blocks**, and how often the verdict
is the same from one run to the next. Every verdict needs proof: a success must quote the page, a block must
be explained by a barrier found on the page, otherwise the visit is reported as "stuck, cause unclear".

## Replays

Every visit can be watched again as an animated GIF: what the visitor saw, the thought behind each move,
where Karim's click really landed (green = hit, red = missed), what Fatima's screen reader announced,
and a final SUCCEEDED / BLOCKED card. The Streamlit app shows one replay per visitor with a download
button; on the command line, `--replay DIR` saves them.

Tests (offline visitors, no API key): `pytest -q`

## Real websites, safely

- **Task discovery:** AccessTwin reads the page and proposes the journeys real visitors come for (search, contact, sign-up…).
- **Safe mode** (on by default for every non-local site): any request that would send data is stopped, so no form is
  ever submitted. Reaching that point counts as finishing the journey.
- Cookie banners are closed before the visit; long pages are scrolled; Fatima uses the screen-reader element list
  ("rotor") to jump to named links, buttons and fields, like real screen-reader users do.

## The demo: BrokenBank

`demo_site/brokenbank.py` serves the same sign-up form twice. `/broken` hides one trap per visitor;
`/fixed` repairs them. Result: **0/4 visitors succeed on `/broken`, 4/4 on `/fixed`.**

## Honest limits

Virtual visitors are an approximation. They help developers find blockers early; they do not replace testing
with real people with disabilities.

## Built with

Python, Playwright, Anthropic API (Claude), axe-core, Streamlit, Flask.
