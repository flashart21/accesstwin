"""AccessTwin web interface. Run:  python -m streamlit run app.py

Four screens, one at a time: home, live visits, report, method and standards."""

import base64
import os
import re
import queue
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

try:
    import playwright  # noqa: F401
except ImportError:  # usually: Streamlit was started from another Python (Anaconda) than the project venv
    st.error("Playwright is not installed in the Python that runs this app "
             f"(`{sys.executable}`). Start the app from the project environment:\n\n"
             "```\nsource .venv/bin/activate\npip install -r requirements.txt\n"
             "python -m playwright install chromium\npython -m streamlit run app.py\n```")
    st.stop()

from accesstwin import config, html_report, replay, report, runner, ui
from accesstwin.personas import ALL

st.set_page_config(page_title="AccessTwin", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

state = st.session_state
PERSONAS = {k: cls() for k, cls in ALL.items()}
DEMO = "http://127.0.0.1:5001"
SOURCE = "https://github.com/flashart21/accesstwin"
for k, v in {"screen": "home", "gifs": {}, "timing": {}, "url": "canada.ca", "task": "Renew a passport",
             "success": "", "mode": "own",
             "brain": "claude" if os.getenv("ANTHROPIC_API_KEY") else "offline"}.items():
    state.setdefault(k, v)
for k in PERSONAS:
    state.setdefault(f"use-{k}", True)

# A click while a test runs restarts this script: the old run can no longer show anything, so stop its visitors.
if state.get("running"):
    state.stop_event.set()
    state.running = False
    state.screen = "home"
    state.notice = "The test was stopped."


def go(screen):
    state.screen = screen


def friendly(error):
    """A sentence a person can act on, never a stack trace."""
    text = f"{type(error).__name__}: {error}"
    if "api_key" in text.lower() or "Authentication" in text:
        return "The Claude API key is missing or not valid. Check the .env file, or choose Offline rules in Options."
    if "Executable doesn't exist" in text or "playwright install" in text:
        return "Chromium is not installed for Playwright. Run: python -m playwright install chromium"
    if "ERR_NAME_NOT_RESOLVED" in text or "ERR_INTERNET_DISCONNECTED" in text:
        return "This address could not be found. Check the spelling and the internet connection."
    if "ERR_CONNECTION_REFUSED" in text:
        return "Nothing answers at this address. If it is a local site, start it first."
    if "Overloaded" in text or "RateLimit" in text or "529" in text:
        return "The Claude API is busy. Wait a minute and run the test again."
    return f"Something went wrong during this visit ({type(error).__name__})."


def error_visit(key, error):
    v = runner.Visit(persona=ALL[key]())
    v.status, v.reason = "error", friendly(error)
    return v


def gif(tag, goal, visit):
    """Replays take a second to draw: draw each one once."""
    k = (tag, goal, visit.persona.key)
    if k not in state.gifs:
        state.gifs[k] = replay.make_gif(visit, goal)
    return state.gifs[k]


def ensure_demo(url):
    """BrokenBank starts inside the app when a test needs it: no second terminal."""
    if url.startswith(DEMO):
        from demo_site import brokenbank

        if not brokenbank.start_in_background():
            raise RuntimeError("The BrokenBank demo could not start: port 5001 is used by another program.")


# ------------------------------------------------------------------------------------------------ header
def header():
    with st.container(horizontal=True, key="top", vertical_alignment="center"):
        st.button("AccessTwin", type="tertiary", key="brand", on_click=go, args=("home",))
        st.space("stretch")
        st.button("How it works", type="tertiary", key="nav-how", on_click=go, args=("method",))


# ------------------------------------------------------------------------------------------------ home
def address(text):
    text = text.strip()
    if not text or re.match(r"^https?://", text):
        return text
    local = text.startswith(("127.0.0.1", "localhost"))
    return ("http://" if local else "https://") + text


def start(kind):
    state.job = kind
    state.screen = "live"


def home():
    st.markdown(ui.title("See where your website stops people."), unsafe_allow_html=True)
    if state.get("notice"):
        st.info(state.pop("notice"))
    if state.get("error"):
        st.error(state.pop("error"))
    ready = state.url.strip() and (state.task.strip() or state.mode == "auto") and any(
        state[f"use-{k}"] for k in PERSONAS)
    with st.container(horizontal=True, key="search", vertical_alignment="center", gap="small"):
        st.text_input("Website address", key="url", placeholder="yourwebsite.com", label_visibility="collapsed")
        st.text_input("What should visitors do?", key="task", placeholder="What should visitors do?",
                      label_visibility="collapsed", disabled=state.mode == "auto")
        st.button("Start", type="primary", disabled=not ready, on_click=start, args=("test",))
    with st.container(horizontal=True, key="demo"):
        st.button("Watch the demo", type="tertiary", on_click=start, args=("demo",))
    st.markdown(ui.home_strip(), unsafe_allow_html=True)
    with st.expander("Options"):
        o1, o2 = st.columns(2, gap="large")
        with o1:
            st.radio("Task", ["own", "auto"], key="mode", horizontal=True,
                     format_func=lambda m: "The task I typed" if m == "own" else "Find the main tasks for me")
            if state.mode == "auto":
                st.slider("How many tasks", 1, 4, 2, key="n_tasks")
            st.text_input("Text that proves the task is done", key="success")
        with o2:
            for k, p in PERSONAS.items():
                st.checkbox(f"{p.name}, {ui.DISABILITY[k].lower()}", key=f"use-{k}")
            st.radio("Engine", ["claude", "offline"], key="brain", horizontal=True,
                     format_func=lambda m: "Claude" if m == "claude" else "Offline rules (demo only)")


# ------------------------------------------------------------------------------------------------ live
def b64_frame(persona, step):
    return base64.b64encode(replay.jpeg(replay.frame(persona, step, 0).crop((0, 0, replay.W, 600)),
                                        width=720)).decode()


def announced(step):
    text = (step.marks or {}).get("announce") or step.outcome
    text = re.sub(r"^\s*-\s*", "", str(text))
    text = re.split(r":?\s*-\s*/url:", text)[0]  # the link's address is not what a screen reader says first
    return text.strip()[:90]


def run_live(url, goal, keys, brain, success, label):
    """All visitors at once, one browser each; each panel follows one visit live."""
    ensure_demo(url)
    stop = state.stop_event = threading.Event()
    state.running = True
    area = st.empty()
    with area.container():
        t, s = st.columns([6, 1], vertical_alignment="center")
        t.markdown(ui.title(goal, left=True), unsafe_allow_html=True)
        note = t.empty()
        s.button("Stop", key=f"stop-{label}", use_container_width=True)
        cols = st.columns(4, gap="medium")
        slots = {k: (col.empty(), col.empty()) for col, k in zip(cols, keys)}
    for _ in range(12):  # replace what the previous screen left below, so nothing stale shows during the visits
        st.empty()
    reader = []
    for k in keys:
        panel, cap = slots[k]
        panel.markdown(ui.live_panel_reader([]) if k == "sarah" else ui.live_panel_wait(), unsafe_allow_html=True)
        cap.markdown(ui.live_caption(PERSONAS[k], "run", "Opening the website"), unsafe_allow_html=True)

    events, visits, started = queue.Queue(), {}, time.time()
    pool = ThreadPoolExecutor(max_workers=len(keys))
    try:
        jobs = {pool.submit(runner.visit_alone, url, goal, k, brain, success, None,
                            lambda p, step: events.put((p, step)), stop): k for k in keys}
        while len(visits) < len(keys):
            note.markdown(ui.sub(f"{label}{url}"), unsafe_allow_html=True)
            latest = {}
            while not events.empty():
                p, step = events.get()
                latest[p.key] = (p, step)
                if p.key == "sarah":
                    reader.append(announced(step))
            for k, (p, step) in latest.items():
                if k in visits:
                    continue
                panel, cap = slots[k]
                panel.markdown(ui.live_panel_reader(reader) if k == "sarah" else ui.live_panel_image(b64_frame(p, step)),
                               unsafe_allow_html=True)
                cap.markdown(ui.live_caption(p, "run", step.thought), unsafe_allow_html=True)
            for job, k in jobs.items():
                if k in visits or not job.done():
                    continue
                try:
                    v = job.result()
                except Exception as e:  # one visitor's failure must not end the others' visits
                    v = error_visit(k, e)
                visits[k] = v
                slots[k][1].markdown(ui.live_caption(v.persona, ui.state_of(v), v.reason), unsafe_allow_html=True)
            time.sleep(0.25)
    finally:
        if len(visits) < len(keys):
            stop.set()
        pool.shutdown(wait=False)
    state.running = False
    state.timing[goal] = state.timing.get(goal, 0) + time.time() - started
    area.empty()
    return [visits[k] for k in keys]


def live():
    keys = [k for k in PERSONAS if state[f"use-{k}"]]
    brain = state.brain
    state.timing, state.gifs = {}, {}
    try:
        if state.get("job") == "demo":
            task, keys = "Create an account", list(PERSONAS)
            out = {}
            for label, path in (("Before the fix: ", "/broken"), ("After the fix: ", "/fixed")):
                out[label] = run_live(DEMO + path, task, keys, brain, "Welcome", label)
            state.result = {"kind": "demo", "task": task, "url": DEMO, "before": out["Before the fix: "],
                            "after": out["After the fix: "]}
        else:
            url, success = address(state.url), state.success.strip()
            if state.mode == "auto":
                with st.spinner("Finding the main tasks"):
                    goals = [t.goal for t in runner.discover_tasks(url, state.get("n_tasks", 2), brain)]
            else:
                goals = [state.task.strip()]
            results = {g: run_live(url, g, keys, brain, success if state.mode == "own" else "", "") for g in goals}
            state.result = {"kind": "test", "url": url, "results": results}
        state.screen = "report"
    except Exception as e:
        state.running = False
        state.error = friendly(e)
        state.screen = "home"
    st.rerun()


# ------------------------------------------------------------------------------------------------ report
NUMBERS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"]


def toggle(key):
    state[key] = not state.get(key, False)


def visitor_rows(visits, tag):
    with st.container(key="rows"):
        for i, v in enumerate(visits):
            s = ui.state_of(v)
            issues = report.main_issues(v)
            if s == "ok":
                text = "Made it."
            elif issues:
                text = " ".join(dict.fromkeys(ui.plain(issue) for issue, _ in issues))
            else:
                text = ui.short(v.reason, 90) + "."
            a, b, c = st.columns([1.3, 5, 1.2], vertical_alignment="center")
            a.markdown(f"<div class='vname'>{v.persona.name}</div>", unsafe_allow_html=True)
            color = ui.CLAY if s in ("ko", "unclear") else ui.INK
            b.markdown(f"<div class='plain' style='color:{color}'>{text}</div>", unsafe_allow_html=True)
            key = f"fix-{tag}-{v.persona.key}"
            if issues:
                c.button("Hide the fix" if state.get(key) else "See the fix", type="tertiary", key=f"b-{key}",
                         on_click=toggle, args=(key,))
                if state.get(key):
                    for issue, count in issues:
                        st.markdown(ui.fix_box(issue, count), unsafe_allow_html=True)
            if i < len(visits) - 1:
                st.markdown("<hr>", unsafe_allow_html=True)


def replays(tag, goal, visits):
    with st.expander("Replays and every step"):
        for v in visits:
            st.markdown(f"**{v.persona.name}**")
            left, right = st.columns([3, 2], gap="large")
            if v.steps:
                left.image(gif(tag, goal, v), use_container_width=True)
            with right:
                for s in v.steps:
                    st.markdown(f"{s.number}. {s.thought}")


def report_screen():
    r = state.get("result")
    if not r:
        go("home")
        st.rerun()
    if r["kind"] == "demo":
        (b, n), (a, _) = report.score(r["before"]), report.score(r["after"])
        results = {f"{r['task']}, before the fix": r["before"], f"{r['task']}, after the fix": r["after"]}
        fixes = len({issue.rule for v in r["before"] for issue, _ in report.main_issues(v)})
        if b == 0 and a == n and 0 < fixes < len(NUMBERS):
            title = f"{NUMBERS[fixes]} fix{'es' if fixes > 1 else ''} let everyone in."
        else:
            title = f"{a} of {n} people made it after the fix."
        url = f"{DEMO}/broken"
    else:
        results = r["results"]
        ok = sum(report.score(vs)[0] for vs in results.values())
        n = sum(report.score(vs)[1] for vs in results.values())
        title = "Everyone made it." if n and ok == n else f"{ok} of {n} people made it."
        url = r["url"]
    t, d = st.columns([5, 1.3], vertical_alignment="center")
    t.markdown(ui.title(title, left=True), unsafe_allow_html=True)
    d.download_button("Download report", html_report.as_html(url, results), "accesstwin-report.html",
                      mime="text/html", use_container_width=True)
    if r["kind"] == "demo":
        st.markdown(ui.duo(b, a, n), unsafe_allow_html=True)
        visitor_rows(r["before"], "before")
        replays("before", r["task"], r["before"])
    else:
        for goal, visits in results.items():
            ok, n = report.score(visits)
            if len(results) > 1:
                st.markdown(ui.sub(goal), unsafe_allow_html=True)
            st.markdown(ui.one(ok, n, "made it"), unsafe_allow_html=True)
            visitor_rows(visits, f"t-{goal}")
            replays("test", goal, visits)
    st.button("Test another website", type="tertiary", key="again", on_click=go, args=("home",))


# ------------------------------------------------------------------------------------------------ how it works
def method_screen():
    st.markdown(ui.title("How it works", left=True), unsafe_allow_html=True)
    st.markdown(ui.how(PERSONAS.values()), unsafe_allow_html=True)
    st.markdown("<div class='calm'>Each visitor gets only what they can perceive. Claude plays the visitor, a real "
                "browser does the clicks, and axe-core names the WCAG criterion that stopped them.</div>"
                "<div class='calm'>On 90 test cases with a known answer, 87 verdicts were correct (97 %), measured on "
                "version 1.0.0.</div>"
                "<div class='calm'>This is a simulation, not a replacement for real users. Forms on real sites are "
                "never sent. CAPTCHAs and bot walls are never bypassed.</div>", unsafe_allow_html=True)


# ------------------------------------------------------------------------------------------------ page
header()
{"home": home, "live": live, "report": report_screen, "method": method_screen}[state.screen]()
