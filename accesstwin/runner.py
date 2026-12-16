"""Runs each visitor on a website: perceive -> decide -> act, until success, giving up or the step limit."""

from contextlib import contextmanager
from dataclasses import dataclass, field

from playwright.sync_api import sync_playwright

from . import audit, config
from .brain import BRAINS
from .personas import ALL


@dataclass
class Step:
    number: int
    thought: str
    action_text: str
    outcome: str
    screenshot: bytes = b""


@dataclass
class Visit:
    persona: object
    status: str = "running"  # success | blocked | out_of_steps | error
    steps: list = field(default_factory=list)
    reason: str = ""
    issues: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)

    @property
    def blocked_step(self):
        return self.steps[-1] if self.steps and self.status != "success" else None


def describe(act):
    if act.action in ("click", "type_text") and act.element_id >= 0:
        extra = f' "{act.text}"' if act.text else ""
        return f"{act.action} [{act.element_id}]{extra}"
    if act.action == "type_text":
        return f'type "{act.text}"'
    return act.action


@contextmanager
def browser():
    with sync_playwright() as p:
        kwargs = {"executable_path": config.CHROMIUM_PATH} if config.CHROMIUM_PATH else {}
        b = p.chromium.launch(**kwargs)
        try:
            yield b
        finally:
            b.close()


def run_visit(b, url, task, persona_key, brain="claude", success_text="", max_steps=None, seed=7, on_step=None):
    persona = ALL[persona_key](seed=seed)
    visit = Visit(persona=persona)
    mind = BRAINS[brain](persona, task)
    context = b.new_context(viewport={"width": 1000, "height": 800})
    page = context.new_page()
    misses_in_a_row = 0
    try:
        page.goto(url)
        for number in range(1, (max_steps or config.MAX_STEPS) + 1):
            if success_text and success_text.lower() in page.locator("body").inner_text().lower():
                visit.status = "success"
                visit.reason = f'The page shows "{success_text}".'
                break
            perception = persona.perceive(page)
            act = mind.decide(perception, visit.steps)
            if act.action == "done":
                visit.status = "success" if not success_text else "blocked"
                visit.reason = act.thought if not success_text else "Thought the task was done, but the page does not confirm it."
                visit.steps.append(Step(number, act.thought, "done", visit.reason, page.screenshot(type="jpeg", quality=60)))
                break
            if act.action == "give_up":
                visit.status = "blocked"
                visit.reason = act.thought
                visit.steps.append(Step(number, act.thought, "give up", "gave up", page.screenshot(type="jpeg", quality=60)))
                break
            outcome = persona.execute(page, act, perception)
            page.wait_for_load_state()
            page.wait_for_timeout(150)
            misses_in_a_row = misses_in_a_row + 1 if "missed" in outcome else 0
            step = Step(number, act.thought, describe(act), outcome, page.screenshot(type="jpeg", quality=60))
            visit.steps.append(step)
            if on_step:
                on_step(persona, step)
            if misses_in_a_row >= 3:
                visit.status = "blocked"
                visit.reason = "Missed the same kind of target three times in a row and gave up."
                break
        else:
            visit.status = "out_of_steps"
            visit.reason = f"Still not finished after {len(visit.steps)} steps."
        if visit.status in ("running", "out_of_steps") and success_text and \
                success_text.lower() in page.locator("body").inner_text().lower():
            visit.status = "success"
            visit.reason = f'The page shows "{success_text}".'
        if visit.status != "success":
            visit.issues = audit.audit_page(page, persona_key)
    except Exception as exc:  # keep the other visitors running
        visit.status = "error"
        text = str(exc)
        if "ERR_CONNECTION_REFUSED" in text or "ERR_NAME_NOT_RESOLVED" in text:
            visit.reason = (f"Cannot open {url}: the website does not answer. "
                            "If it is the demo site, start it with: python -m demo_site.brokenbank")
        elif "authentication" in text.lower() or "api_key" in text.lower() or "api key" in text.lower():
            visit.reason = "The Anthropic API key is missing or wrong: check ANTHROPIC_API_KEY in .env, then restart."
        else:
            visit.reason = f"{type(exc).__name__}: {text.splitlines()[0][:300]}"
    finally:
        visit.usage = mind.usage
        context.close()
    return visit


def run_all(url, task, persona_keys, brain="claude", success_text="", max_steps=None, on_step=None):
    with browser() as b:
        return [run_visit(b, url, task, k, brain, success_text, max_steps, on_step=on_step) for k in persona_keys]
