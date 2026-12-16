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
- **Audit:** axe-core (`axe-playwright-python`), contrast and target-size checks, `textstat` for readability
- **Interface:** Streamlit · **Demo site:** Flask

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
python -m accesstwin http://127.0.0.1:5001/broken --task "Create an account" --success Welcome
python -m accesstwin http://127.0.0.1:5001/fixed  --success Welcome --offline   # no API key
```

Tests (offline visitors, no API key): `pytest -q`

## The demo: BrokenBank

`demo_site/brokenbank.py` serves the same sign-up form twice. `/broken` hides one trap per visitor;
`/fixed` repairs them. Result: **0/4 visitors succeed on `/broken`, 4/4 on `/fixed`.**

## Honest limits

Virtual visitors are an approximation. They help developers find blockers early; they do not replace testing
with real people with disabilities.

## Built with

Python, Playwright, Anthropic API (Claude), axe-core, textstat, Streamlit, Flask.
