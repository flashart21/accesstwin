"""Runs each visitor on a website: perceive -> decide -> act, until success, giving up or the step limit."""

import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from urllib.parse import urlparse
from dataclasses import dataclass, field

from playwright.sync_api import sync_playwright

from . import audit, config, hosting
from .brain import BRAINS, judge
from .site import SafeMode, dismiss_cookies, is_local, open_page, refused_by_site, settle
from .personas import ALL


@dataclass
class Step:
    number: int
    thought: str
    action_text: str
    outcome: str
    screenshot: bytes = b""
    marks: dict | None = None  # click point / focused element, for the replay video


@dataclass
class Visit:
    persona: object
    status: str = "running"  # success | blocked | out_of_steps | error
    steps: list = field(default_factory=list)
    reason: str = ""
    issues: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    final_url: str = ""

    @property
    def blocked_step(self):
        return self.steps[-1] if self.steps and self.status != "success" else None


SUBMIT_TASK = re.compile(r"\b(sign ?up|register|create|subscribe|send|submit|contact form|fill|book|order|"
                         r"buy|apply online|log ?in|enrol|enroll|request|report)\b", re.I)


def is_submit_task(task):
    """Does the task end by sending a form (create an account, send a message)? Otherwise it is about
    finding something, and only the judge can say it is done."""
    task = (task or "").strip()
    if re.match(r"(find|look|locate|check|read|learn|see|get|discover|what|where|when|how|which)\b", task, re.I):
        return bool(re.search(r"\b(and|then) (send|submit|fill|register|sign)", task, re.I))
    return bool(SUBMIT_TASK.search(task))


LOOKING_AROUND_LIMIT = 14
MAX_REJECTED = 2


def _going_in_circles(steps):
    """A real person stops when nothing they do helps. So do the visitors (and the test costs less)."""
    last = [s.action_text for s in steps[-10:]]
    if len(last) >= 4 and len(set(last[-4:])) == 1 and not last[-1].startswith(("press_tab", "press_shift_tab", "press_down", "press_up", "scroll")):
        return f"Did the same thing four times in a row ({last[-1]}) without getting anywhere, and gave up."
    if len(last) == 10 and all(a.startswith("scroll") for a in last):
        return "Scrolled up and down ten times without finding the way, and gave up."
    return ""


IN_FORM_JS = """sel => { const e = sel ? document.querySelector(sel) : document.activeElement;
    return !!(e && e.closest && e.closest('form, [role=form]')); }"""


def _submit_like(page, act, perception):
    """Could this action send a form? Pressing Enter or Space, or clicking a button, inside a form.
    (A chat widget or a tracker that sends data when you press a key is not "sending the form".)"""
    if act.action in ("press_enter", "press_space"):
        sel = None
    elif act.action == "click":
        el = perception.elements.get(act.element_id)
        if el is None or not (el.tag == "button" or (el.tag == "input" and el.type in ("submit", "image"))
                              or (el.tag not in ("a", "input", "select", "textarea") and el.clickable)):
            return False
        sel = f'[data-at-id="{el.id}"]'
    else:
        return False
    try:
        return page.evaluate(IN_FORM_JS, sel)
    except Exception:
        return False


CAPTCHA_FIELD_JS = """sel => {
    const e = sel ? document.querySelector(sel) : document.activeElement;
    if (!e || !['INPUT', 'TEXTAREA'].includes(e.tagName)) return false;
    const label = e.labels && e.labels.length ? [...e.labels].map(l => l.innerText).join(' ') : '';
    const text = [e.name, e.id, e.className, e.placeholder, e.getAttribute('aria-label'), e.title, label]
        .join(' ').toLowerCase();
    return /captcha|code (in|dans|de) l?.?image|dissimul|characters (in|shown in) the (image|picture)/.test(text);
}"""


def _empty_captcha(page):
    """Is there a CAPTCHA answer box on the page that is still empty?"""
    try:
        return bool(page.evaluate(f"""() => {{ const isCaptcha = {CAPTCHA_FIELD_JS.replace('sel ? document.querySelector(sel) : document.activeElement', 'sel')};
            return [...document.querySelectorAll('input, textarea')].some(e => !e.value && isCaptcha(e)); }}"""))
    except Exception:
        return False


def _is_captcha_field(page, act, perception):
    """Is the visitor about to answer a CAPTCHA? AccessTwin never solves one: they exist to stop robots."""
    if act.action == "type_text":
        el = perception.elements.get(act.element_id) if act.element_id >= 0 else None
        sel = f'[data-at-id="{el.id}"]' if el else None
    elif act.action == "click":
        el = perception.elements.get(act.element_id)
        if el is None or el.tag not in ("input", "textarea"):
            return False
        sel = f'[data-at-id="{el.id}"]'
    else:
        return False
    try:
        return bool(page.evaluate(CAPTCHA_FIELD_JS, sel))
    except Exception:
        return False


def _at_captcha(page, persona_key):
    """The visitor reached the CAPTCHA. The test stops here. If the CAPTCHA is an image with no alternative and
    this visitor cannot solve such an image, it is a barrier; otherwise they reached the end of the form."""
    image_only = any(i.rule == "captcha-no-alternative" for i in audit.own_checks(page))
    if image_only and "captcha-no-alternative" in audit.RELEVANT.get(persona_key, set()):
        return "blocked", ("The form ends with an image CAPTCHA and no audio or text alternative: "
                           "this visitor cannot solve it.")
    return "success", ("Reached the CAPTCHA at the end of the form. AccessTwin never solves CAPTCHAs, so the "
                       "test stops here (nothing was typed in it, nothing was sent).")


def describe(act):
    if act.action in ("click", "type_text") and act.element_id >= 0:
        extra = f' "{act.text}"' if act.text else ""
        return f"{act.action} [{act.element_id}]{extra}"
    if act.action == "type_text":
        return f'type "{act.text}"'
    if act.action == "jump_to":
        return f'jump_to "{act.text}"'
    return act.action


@contextmanager
def browser():
    with sync_playwright() as p:
        path = hosting.chromium_path()
        kwargs = {"executable_path": path} if path else {}
        b = p.chromium.launch(args=hosting.chromium_args(), **kwargs)
        try:
            yield b
        finally:
            b.close()


def _shot(page):
    return page.screenshot(type="jpeg", quality=60)


def _shows(page, text):
    return bool(text) and text.lower() in page.locator("body").inner_text().lower()


def run_visit(b, url, task, persona_key, brain="claude", success_text="", max_steps=None, seed=7, on_step=None,
              safe=None, stop=None):
    """One visitor tries one task. `safe` (default: on for real websites) stops any form from being sent.
    `stop` (a threading.Event) ends the visit early when it is set, e.g. by a Stop button."""
    persona = ALL[persona_key](seed=seed)
    visit = Visit(persona=persona)
    mind = BRAINS[brain](persona, task)
    context = b.new_context(viewport={"width": 1000, "height": 800}, locale="en-US")
    local = is_local(url)
    safe_mode = SafeMode() if (safe if safe is not None else not local) else None
    if hosting.hosted():  # a public server: the browser may only reach public websites (and the demo)
        hosting.Guard().install(context)  # installed first, so it runs after safe mode
    if safe_mode and not is_submit_task(task):
        safe_mode.counts = False  # finding information: a stopped request never means "done"
    if safe_mode:
        safe_mode.install(context)
    page = context.new_page()
    misses_in_a_row = 0
    captcha_left = False  # was a CAPTCHA box still empty when the visitor sent the form?
    rejected = 0  # times the visitor said "done" and the check said "not yet"
    looking_around = 0  # clicks and scrolls in a row that neither changed the page nor filled anything
    try:
        open_page(page, url)
        settle(page)
        dismiss_cookies(page)
        for number in range(1, (max_steps or config.MAX_STEPS) + 1):
            if stop is not None and stop.is_set():
                visit.status, visit.reason = "error", "Stopped before the end."
                break
            if _shows(page, success_text):
                visit.status, visit.reason = "success", f'The page shows "{success_text}".'
                break
            if safe_mode and safe_mode.counts and safe_mode.stopped and captcha_left:
                # the form went off without its CAPTCHA: judge it as reaching the CAPTCHA, not as sending it
                visit.status, visit.reason = _at_captcha(page, persona_key)
                break
            if safe_mode and safe_mode.counts and safe_mode.stopped:
                ok, why = _confirm_sent(task, visit.steps, brain)
                visit.status = "success" if ok else "blocked"
                visit.reason = ("Reached the end of the form and sent it (stopped by safe mode: nothing was sent). "
                                f"Stopped request: {safe_mode.stopped[0]}" if ok else
                                f"Sent the form without knowing what was in it: {why}")
                break
            if not local and refused_by_site(page):
                visit.status = "refused"
                visit.reason = ("The website showed a bot-protection page (\"Access denied\") to the test browser. "
                                "This is not an accessibility problem and is not counted. Test a staging site or "
                                "ask the site owner to allow AccessTwin.")
                visit.steps.append(Step(number, "This page is a security wall, not the website.", "stop",
                                        visit.reason, _shot(page)))
                break
            perception = persona.perceive(page)
            act = mind.decide(perception, visit.steps)
            if act.action == "done":
                ok, why = _confirm(page, task, success_text, brain)
                if not ok and rejected < MAX_REJECTED:  # a real person who is told "not yet" keeps looking
                    rejected += 1
                    visit.steps.append(Step(number, act.thought, "done",
                                            f"not yet: this page does not show that the goal is reached ({why})",
                                            _shot(page)))
                    continue
                visit.status = "success" if ok else "blocked"
                visit.reason = act.thought if ok else f"Believed the task was done, but it was not: {why}"
                visit.steps.append(Step(number, act.thought, "done", visit.reason, _shot(page)))
                break
            if act.action == "give_up":
                visit.status, visit.reason = "blocked", act.thought
                visit.steps.append(Step(number, act.thought, "give up", "gave up", _shot(page)))
                break
            if safe_mode:
                safe_mode.host = urlparse(page.url).hostname or ""
                safe_mode.armed = _submit_like(page, act, perception)
                if safe_mode.armed:  # after the send the page is gone: look now
                    captcha_left = _empty_captcha(page)
            if _is_captcha_field(page, act, perception):
                visit.status, visit.reason = _at_captcha(page, persona_key)
                visit.steps.append(Step(number, act.thought, describe(act), visit.reason, _shot(page)))
                break
            before_url = page.url
            outcome = persona.execute(page, act, perception)
            settle(page, max_wait_ms=3000 if act.action in ("click", "press_enter", "press_space") else 0)
            if page.url != before_url:  # a new page may show its own cookie banner
                dismiss_cookies(page)
            if safe_mode:
                safe_mode.armed = False
            if safe_mode and safe_mode.counts and safe_mode.stopped:
                outcome += f" (safe mode stopped the form: {safe_mode.stopped[0]})"
            misses_in_a_row = misses_in_a_row + 1 if "missed" in outcome else 0
            searching = act.action in ("click", "scroll_down", "scroll_up") and page.url == before_url
            looking_around = looking_around + 1 if searching else 0
            step = Step(number, act.thought, describe(act), outcome, _shot(page), persona.last)
            visit.steps.append(step)
            if on_step:
                on_step(persona, step)
            stuck = _going_in_circles(visit.steps)
            if stuck:
                visit.status, visit.reason = "blocked", stuck
                break
            if looking_around >= LOOKING_AROUND_LIMIT:
                visit.status = "blocked"
                visit.reason = (f"Looked all over the same page for {looking_around} steps (clicking and scrolling) "
                                "without finding the way, and gave up.")
                break
            if misses_in_a_row >= 3:
                visit.status = "blocked"
                visit.reason = "Missed the same kind of target three times in a row and gave up."
                break
        else:
            visit.status = "out_of_steps"
            visit.reason = f"Still not finished after {len(visit.steps)} steps."
        if visit.status == "out_of_steps" and (_shows(page, success_text) or (safe_mode and safe_mode.counts and safe_mode.stopped)):
            visit.status, visit.reason = "success", "Finished on the last step."
        if visit.status not in ("success", "refused"):
            visit.issues = audit.audit_page(page, persona_key)
            relevant = audit.RELEVANT.get(persona_key, set())
            if visit.status in ("blocked", "out_of_steps") and not any(i.rule in relevant for i in visit.issues):
                visit.status = "stuck"
                visit.reason = ("Got stuck, but no accessibility barrier for this visitor was found on the page "
                                "where they stopped: the task may be unclear or the site confusing. "
                                f"Visitor's words: {visit.reason}")
    except Exception as exc:  # keep the other visitors running
        visit.status = "error"
        text = str(exc)
        if local and "ERR_CONNECTION_REFUSED" in text:
            visit.reason = (f"Cannot open {url}: nothing answers at this address. "
                            "If it is the demo site, start it with: python -m demo_site.brokenbank")
        elif "ERR_NAME_NOT_RESOLVED" in text:
            visit.reason = f"Cannot open {url}: this address does not exist, or the internet connection is down."
        elif "Page.goto" in text:
            visit.reason = (f"Cannot open {url}: the website did not answer (tried 4 times). "
                            f"Network error: {text.splitlines()[0][:160]}")
        elif "authentication" in text.lower() or "api_key" in text.lower() or "api key" in text.lower():
            visit.reason = "The Anthropic API key is missing or wrong: check ANTHROPIC_API_KEY in .env, then restart."
        else:
            visit.reason = f"{type(exc).__name__}: {text.splitlines()[0][:300]}"
    finally:
        visit.usage = mind.usage
        try:
            visit.final_url = page.url
        except Exception:
            pass
        context.close()
    return visit


def _confirm(page, task, success_text, brain):
    """When a visitor says 'done', check it independently."""
    if success_text:
        return _shows(page, success_text), f'the page does not show "{success_text}"'
    if brain != "claude":
        return True, ""
    return judge(task, page.url, page.title(), page.locator("body").inner_text())


BLIND_TYPING = re.compile(r'you typed "[^"]*" into: - (textbox|searchbox|combobox)(:|\s*$|\s*\[)', re.M)


def _confirm_sent(task, steps, brain):
    """A form sent blindly is not a success: the visitor typed into a field the screen reader announced
    with no name at all, so they could not know what they were answering."""
    for s in steps:
        if BLIND_TYPING.search(s.outcome):
            return False, (f"at step {s.number} they typed into a field announced with no name "
                           f"({s.outcome[:120]})")
    return True, ""


def visit_alone(url, task, key, brain, success_text, max_steps, on_step, stop):
    """One visitor in a browser of their own, so the visitors can run side by side."""
    with browser() as b:
        return run_visit(b, url, task, key, brain, success_text, max_steps, on_step=on_step, stop=stop)


def run_all(url, task, persona_keys, brain="claude", success_text="", max_steps=None, on_step=None,
            parallel=True, stop=None):
    """Every visitor tries the task: side by side (one browser each, about 4x faster) or one after the other.
    Each visit is the same either way; the results come back in the order of persona_keys."""
    if not parallel or len(persona_keys) < 2:
        with browser() as b:
            return [run_visit(b, url, task, k, brain, success_text, max_steps, on_step=on_step, stop=stop)
                    for k in persona_keys]
    with ThreadPoolExecutor(max_workers=len(persona_keys)) as pool:
        jobs = [pool.submit(visit_alone, url, task, k, brain, success_text, max_steps, on_step, stop) for k in persona_keys]
        return [j.result() for j in jobs]


def discover_tasks(url, n=4, brain="claude"):
    from .discover import discover

    with browser() as b:
        context = b.new_context(viewport={"width": 1000, "height": 800}, locale="en-US")
        if hosting.hosted():
            hosting.Guard().install(context)
        return discover(context.new_page(), url, n, brain)


def run_tasks(url, tasks, persona_keys, brain="claude", max_steps=None, on_step=None, parallel=True):
    """Every visitor tries every task. Returns {task goal: [Visit, ...]}."""
    results = {}
    for task in tasks:
        goal = getattr(task, "goal", task)
        results[goal] = run_all(url, goal, persona_keys, brain, "", max_steps, on_step, parallel)
    return results
