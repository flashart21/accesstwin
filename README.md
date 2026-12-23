# ♿ AccessTwin

**Virtual visitors with disabilities test your website, before real people get stuck.**

Automated accessibility checkers read your code one page at a time. AccessTwin does something different: it sends
AI-driven visitors with real limits through a real browser, asks them to finish a task (sign up, pay, book…) and
shows **who got stuck, where, and how to fix it**.

| Visitor | Limits | Typical trap |
|---|---|---|
| 👁️ **Sarah**, blind | Keyboard only (Tab, Enter, Space, arrows), perceives the page through the accessibility tree (what a screen reader announces) | Clickable `<div>` buttons, unnamed icons |
| 👴 **George**, 78, low vision | Sees a blurred page, cannot read low-contrast text | Pale labels and hints |
| ✋ **Mike**, hand tremor | Every click lands 7.5–11 px away from where he aims: a 24 × 24 px target is always hit, a 9 × 9 px one never | Targets smaller than 24 × 24 px |
| 📖 **Emma**, dyslexia | Understands short, plain sentences only | Technical error messages |

## Live demo

Try it online: **[accesstwin.streamlit.app](https://accesstwin.streamlit.app/)**. On the public version, tests run one at a time, tests with Claude are limited, and only public websites can be tested.

## How it works

```
for each visitor:
    perceive  -> what THIS visitor can perceive (accessibility tree, blurred screenshot, visible text)
    decide    -> Claude role-plays the visitor and returns the next action as JSON
    act       -> Playwright performs it (keyboard only for Sarah, imprecise clicks for Mike…)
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

python -m streamlit run app.py            # then click "Try the demo"
```

The app starts the BrokenBank demo site by itself (`python -m demo_site.brokenbank` still works on its own).
The four visitors run side by side, each in their own browser: on gov.uk a test takes 17 s instead of 55 s
(`--sequential` on the command line runs them one after the other).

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
BrokenBank (broken and fixed), GOV.UK, Canada.ca, the W3C site, and the W3C's own "Before and After" demo
(the inaccessible and the accessible version of the same pages).

```bash
python -m accesstwin.bench --runs 3      # writes bench-results.md and bench-results.json
```

Results of version 1.0.0 (10 cases, 4 visitors, 3 runs each, 20 December 2026):

| Measure | Result |
|---|---|
| Verdicts checked against the known answer | **90** |
| Correct verdicts | **87 (97 %)** |
| False successes (a barrier hidden) | 2 |
| False blocks (stuck on a page that works) | 1 |
| Blocked for the wrong reason | 0 |
| Same verdict on every run | 94 % |

What went wrong, honestly:
- **2 false successes**, both on the W3C *inaccessible* survey (`w3c-survey-before`): the blind visitor did not fill
  in the unlabeled fields; she followed the demo's own "Accessible Survey Page" link and sent that version of the
  form instead. On a real site, using an accessible alternative is fine; for this test case it hides the barrier.
  In the third run she refused to guess the unlabeled fields and was correctly blocked.
- **1 false block**: on GOV.UK, the low-vision visitor scrolled the home page ten times without spotting the
  "bank holidays" route, in 1 run out of 3.

Every verdict needs proof: a success on a "find information" task must quote the page (a quote that is not on the
page is refused), a block must be explained by a barrier found on the page for that visitor, otherwise the visit is
reported as "stuck, cause unclear". A visit that failed because of the network or the API is reported as an
error and not scored.

## Real websites: a small study

The four visitors were given one "find information" task each on eight public websites. Full write-up, with the
barriers found and the limits: [study/STUDY.md](study/STUDY.md).

| Site | Score | Main finding |
|---|---|---|
| gov.uk | 4/4 | nothing blocking |
| canada.ca | 4/4 | nothing blocking |
| a11yproject.com | 4/4 | nothing blocking |
| w3.org/WAI | 3/4 | low-vision visitor lost his way |
| ontario.ca | 2/4 | one visitor lost in menus, one rate-limited by the site |
| um6p.ma | 2/4 | low-contrast text blocks the low-vision visitor |
| toronto.ca | 1/4 | only the screen-reader user found the schedule; 16 targets under 24 px |
| cnss.ma | not counted | the site's firewall rejects automated browsers |

## Replays

Every visit can be watched again as an animated GIF: what the visitor saw, the thought behind each move,
where Mike's click really landed (green = hit, red = missed), what Sarah's screen reader announced,
and a final SUCCEEDED / BLOCKED card. The Streamlit app shows one replay per visitor with a download
button; on the command line, `--replay DIR` saves them.

Tests (offline visitors, no API key): `pytest -q` (34 tests)

## Real websites, safely

- **Task discovery:** AccessTwin reads the page and proposes the journeys real visitors come for (search, contact, sign-up…).
- **Safe mode** (on by default for every non-local site): any request that would send data is stopped, so no form is
  ever submitted. Reaching that point counts as finishing the journey, unless the visitor typed into a field the
  screen reader announced with no name (a form sent blindly is not a success).
- **CAPTCHAs are never solved.** When a visitor reaches one, the test stops there: it counts as reaching the end
  of the form, unless the CAPTCHA is an image with no alternative and the visitor cannot see it (then it is the barrier).
- **Bot walls and rate limits** ("Access denied", "Request rejected", "Too many requests") are detected and the visit
  is reported as *refused by the site*, not as an accessibility problem. AccessTwin does not try to get around them.
- Cookie banners are closed before the visit (refusing cookies when the banner allows it); long pages are scrolled; Sarah uses the screen-reader element list
  ("rotor") to jump to named links, buttons and fields, like real screen-reader users do.

## Put it online

Set `ACCESSTWIN_HOSTED=1` to run AccessTwin as a public website. Then:
- one test runs at a time, and the others wait their turn;
- each visitor gets 3 tests with Claude per hour, with a daily cap for the whole server;
- the browsers can only open public websites, never the server itself or a private network;
- the Claude key is read from the server's secrets and never shown.

**Streamlit Community Cloud:** deploy `app.py` from this repository with Python 3.12. `packages.txt` installs Chromium. In *Settings > Secrets*, add:

```toml
ACCESSTWIN_HOSTED = "1"
ANTHROPIC_API_KEY = "your-key"
```

Optional settings: `ACCESSTWIN_PARALLEL` (browsers side by side, default 1), `ACCESSTWIN_TESTS_PER_HOUR` (default 3), `ACCESSTWIN_TESTS_PER_DAY` (default 60), `ACCESSTWIN_TEST_SECONDS` (default 420).

**Any Docker host** (Railway, Fly.io, Cloud Run): `docker build -t accesstwin .`, then run it with `-e ANTHROPIC_API_KEY=...` on port 8501, or on `$PORT`.

## The demo: BrokenBank

`demo_site/brokenbank.py` serves the same sign-up form twice. `/broken` hides one trap per visitor;
`/fixed` repairs them. Result: **0/4 visitors succeed on `/broken`, 4/4 on `/fixed`.**

## Honest limits

- Virtual visitors are an approximation. They help developers find blockers early; they do not replace testing
  with real people with disabilities.
- The visitors are played by a language model: the same visit can end differently from one run to the next
  (94 % of the benchmark verdicts are the same on every run). Run a journey more than once before concluding.
- Some sites block automated browsers; they cannot be tested without a staging copy or the owner's agreement.
- "Stuck, cause unclear" means a human should watch the replay: the site may be confusing for everyone, or the
  visitor may have been played badly.

## Built with

Python, Playwright, Anthropic API (Claude), axe-core, Streamlit, Flask.
