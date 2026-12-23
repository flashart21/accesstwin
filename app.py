"""AccessTwin web interface. Run:  python -m streamlit run app.py

Four screens, one at a time: home, live visits, report, method and standards."""

import os
import re
import sys
import time

import streamlit as st


def _secrets_to_environment():
    """On a hosted server the settings (and the API key) live in Streamlit secrets: copy the plain values into
    the environment, where the rest of the code reads them. Nothing is printed."""
    try:
        for name, value in st.secrets.items():
            if isinstance(value, (str, int, float, bool)) and not os.getenv(name):
                os.environ[name] = str(value)
    except Exception:  # no secrets file: a local install
        pass


_secrets_to_environment()

try:
    import playwright  # noqa: F401
except ImportError:  # usually: Streamlit was started from another Python (Anaconda) than the project venv
    st.error("Playwright is not installed in the Python that runs this app "
             f"(`{sys.executable}`). Start the app from the project environment:\n\n"
             "```\nsource .venv/bin/activate\npip install -r requirements.txt\n"
             "python -m playwright install chromium\npython -m streamlit run app.py\n```")
    st.stop()

from accesstwin import config, hosting, html_report, live as background, people, replay, report, runner, ui
from accesstwin.personas import ALL

st.set_page_config(page_title="AccessTwin", layout="wide")


@st.cache_resource(show_spinner="Preparing the browser (first start only)...")
def _browser_on_server():
    return hosting.ensure_browser()


if hosting.hosted() and _browser_on_server():
    st.error(_browser_on_server())
    st.stop()
st.markdown(ui.CSS, unsafe_allow_html=True)

state = st.session_state
PERSONAS = {k: cls() for k, cls in ALL.items()}
DEMO = "http://127.0.0.1:5001"
SOURCE = "https://github.com/flashart21/accesstwin"
for k, v in {"screen": "home", "gifs": {}, "timing": {}, "url": "gov.uk", "task": "Find the dates of the next UK bank holidays",
             "success": "", "mode": "own",
             "brain": "claude" if os.getenv("ANTHROPIC_API_KEY") else "offline"}.items():
    state.setdefault(k, v)
for k in PERSONAS:
    state.setdefault(f"use-{k}", True)



def stop_run():
    run = state.get("run")
    if run and not run.done:
        run.stop.set()


def go(screen):
    if screen != "live":  # leaving the live screen ends the test that was showing there
        stop_run()
        state.run = None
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
    if hosting.credit_gone(text):
        hosting.BUDGET.exhausted = True
        return "The Claude credit for this demo is used up. Watch the demo still works with the offline rules."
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
    if not text or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", text):  # a scheme is kept (others are refused later)
        return text
    local = text.startswith(("127.0.0.1", "localhost"))
    return ("http://" if local else "https://") + text


def start(kind):
    stop_run()
    state.run_brain, state.run_note = state.brain, ""
    # the home page's fields stop existing on the live screen: keep what this test needs
    state.ask = {"url": address(state.url), "task": state.task.strip(), "mode": state.mode,
                 "success": state.success.strip(), "n": state.get("n_tasks", 2)}
    if hosting.hosted():
        if kind == "test":
            why = hosting.refused(address(state.url), allow_demo=False)
            if why:
                state.error = why
                return
        if state.brain == "claude":
            history = state.setdefault("claude_runs", [])
            why = hosting.BUDGET.check(history)
            if why and kind == "test":
                state.error = why + " Watch the demo still works with the offline rules."
                return
            if why:  # the demo goes on, honestly labelled, with the rules that need no API
                state.run_brain = "offline"
                state.run_note = why + " This demo runs with the offline rules instead of Claude."
            else:
                hosting.BUDGET.spend(history)
    state.job, state.run, state.screen = kind, None, "live"


def home():
    st.markdown(ui.hero(), unsafe_allow_html=True)
    ready = state.url.strip() and (state.task.strip() or state.mode == "auto") and any(
        state[f"use-{k}"] for k in PERSONAS)
    with st.container(horizontal=True, key="search", vertical_alignment="center", gap="small"):
        st.text_input("Website address", key="url", placeholder="yourwebsite.com", label_visibility="collapsed")
        st.text_input("What should visitors do?", key="task", placeholder="Find how to...",
                      label_visibility="collapsed", disabled=state.mode == "auto")
        st.button("Start", type="primary", disabled=not ready, on_click=start, args=("test",))
    if state.get("notice"):
        st.info(state.pop("notice"))
    if state.get("error"):
        st.error(state.pop("error"))
    with st.container(horizontal=True, key="sec", vertical_alignment="center"):
        st.markdown("<div class='sec'>The same page, for five people</div>", unsafe_allow_html=True)
        st.space("stretch")
        st.button("Watch the demo", type="primary", key="demo-btn", on_click=start, args=("demo",))
    st.markdown(ui.cards(), unsafe_allow_html=True)
    st.markdown(ui.band(), unsafe_allow_html=True)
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
FOLLOW_EVERY = 4  # seconds: without a click, the stage moves to whoever acted last, at most this often


def new_run():
    keys = [k for k in PERSONAS if state[f"use-{k}"]]
    brain, job = state.get("run_brain", state.brain), state.get("job")
    if job == "demo":
        keys = list(PERSONAS)

        def plan():
            ensure_demo(DEMO)
            return [background.Phase("Before the fix", DEMO + "/broken", "Create an account", "Welcome"),
                    background.Phase("After the fix", DEMO + "/fixed", "Create an account", "Welcome")]
    else:
        ask = state.ask
        url, mode, n = ask["url"], ask["mode"], ask["n"]
        success = ask["success"] if mode == "own" else ""
        task = ask["task"]

        def plan():
            ensure_demo(url)
            goals = [t.goal for t in runner.discover_tasks(url, n, brain)] if mode == "auto" else [task]
            return [background.Phase("", url, g, success) for g in goals]
    state.sel, state.pinned, state.sel_at, state.expand = keys[0], False, 0.0, False
    state.gifs = {}
    return background.LiveRun(plan, keys, brain, ui.state_of, error_visit).start()


def choose(key):
    state.sel, state.pinned = key, True


def toggle_expand():
    state.expand = not state.get("expand", False)


def finish(run):
    """The run has ended: show the report, or say why there is none."""
    state.run = None
    if run.error:
        state.error, state.screen = friendly(run.error), "home"
    elif run.timed_out:
        state.notice, state.screen = "The test took too long and was stopped. Try a simpler task.", "home"
    elif run.stopped:
        state.notice, state.screen = "The test was stopped.", "home"
    elif state.get("job") == "demo":
        (b, before), (a, after) = run.results
        state.result = {"kind": "demo", "task": b.goal, "url": DEMO, "before": before, "after": after}
        state.screen = "report"
    else:
        state.result = {"kind": "test", "url": run.results[0][0].url if run.results else state.ask["url"],
                        "results": {p.goal: visits for p, visits in run.results}}
        state.screen = "report"


@st.fragment(run_every=0.7)
def live_view():
    run = state.get("run")
    if run is None:
        return
    if run.done:
        finish(run)
        st.rerun(scope="app")
    run.seen = time.time()  # this page is still open: the test goes on
    if run.queued:
        n = run.ahead()
        st.markdown(ui.title("Another test is running. Yours starts next." if n <= 1 else
                             f"{n} tests are ahead of yours. It starts on its own.", left=True, extra="live-t"),
                    unsafe_allow_html=True)
        st.button("Cancel", key="stop", on_click=stop_run)
        return
    if state.get("run_note"):
        st.caption(state.run_note)
    phase, tracks = run.phase, dict(run.tracks)
    goal = phase.goal if phase else ("Finding the main tasks" if state.ask["mode"] == "auto" else state.ask["task"])
    t, s = st.columns([6, 1], vertical_alignment="center")
    t.markdown(ui.title(goal, left=True, extra="live-t"), unsafe_allow_html=True)
    if phase:
        label = f"{phase.label}: " if phase.label else ""
        t.markdown(f"<div class='phase'>{label}{phase.url}</div>", unsafe_allow_html=True)
    s.button("Stop", key="stop", on_click=stop_run, use_container_width=True, disabled=run.stopped)
    if not tracks:
        st.markdown(ui.stage("", "", "Opening the website", "run"), unsafe_allow_html=True)
        return
    now = time.time()
    if state.sel not in tracks:
        state.sel = next(iter(tracks))
    if not state.pinned and run.last in tracks and run.last != state.sel and now - state.sel_at >= FOLLOW_EVERY:
        state.sel, state.sel_at = run.last, now
    k = state.sel
    tr = tracks[k]
    big = ui.stage(tr.name, tr.big, tr.thought, tr.state, tr.lines if k == "sarah" else None)
    if state.get("expand"):
        st.markdown(big, unsafe_allow_html=True)
        st.button("Back to the four visitors", key="unexpand", on_click=toggle_expand)
        return
    with st.container(key="stagecols"):
        left, right = st.columns([1, 0.36], gap="medium")
    with left:
        st.markdown(big, unsafe_allow_html=True)
        st.button("Expand", key="expand-btn", on_click=toggle_expand)
    with right, st.container(key="side"):
        for key, tr in tracks.items():
            with st.container(key=f"pick-{key}"):
                st.markdown(ui.pick(key, tr.name, tr.thumb, tr.state, key == k), unsafe_allow_html=True)
                st.button(f"Show {tr.name}", key=f"show-{key}", on_click=choose, args=(key,))


def live_screen():
    if state.get("run") is None:
        try:
            state.run = new_run()
        except Exception as e:
            state.error, state.screen = friendly(e), "home"
            st.rerun()
    live_view()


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
            a, b, c = st.columns([1.6, 5, 1.2], vertical_alignment="center")
            a.markdown(f"<div class='who-row'>{people.head(v.persona.key, 58)}<span class='vname'>"
                       f"{v.persona.name}</span></div>", unsafe_allow_html=True)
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
        every = [v for vs in results.values() for v in vs]
        ok, n = report.score(every)
        refused = sum(v.status == "refused" for v in every)
        counted = [v for v in every if v.status != "refused"]
        unclear = bool(counted) and all(v.status == "stuck" for v in counted)
        if unclear:
            title = "No clear result"
        elif not counted:
            title = "The website refused the test"
        else:
            title = "Everyone made it." if ok == n else f"{ok} of {n} people made it."
        url = r["url"]
    t, d = st.columns([5, 1.3], vertical_alignment="center")
    t.markdown(ui.title(title, left=True), unsafe_allow_html=True)
    if state.get("report_for") is not r:  # the report embeds every replay: build it once, not on every click
        state.report_html, state.report_for = html_report.as_html(url, results), r
    d.download_button("Download report", state.report_html, "accesstwin-report.html",
                      mime="text/html", use_container_width=True)
    if r["kind"] == "demo":
        st.markdown(ui.duo(b, a, n), unsafe_allow_html=True)
        visitor_rows(r["before"], "before")
        replays("before", r["task"], r["before"])
    else:
        notes = []
        if unclear:
            notes.append("No barrier was found. Try a more precise task.")
        if refused:
            notes.append(f"The website refused the test browser for {refused} of {len(every)} visits; "
                         "they are not counted.")
        for line in notes:
            st.markdown(f"<div class='note'>{line}</div>", unsafe_allow_html=True)
        for goal, visits in results.items():
            ok, n = report.score(visits)
            if len(results) > 1:
                st.markdown(ui.sub(goal), unsafe_allow_html=True)
            if n and not unclear:
                st.markdown(ui.one(ok, n, "made it"), unsafe_allow_html=True)
            visitor_rows(visits, f"t-{goal}")
            replays("test", goal, visits)
    st.button("Test another website", type="tertiary", key="again", on_click=go, args=("home",))


# ------------------------------------------------------------------------------------------------ how it works
def method_screen():
    st.markdown(ui.title("How it works", left=True), unsafe_allow_html=True)
    st.markdown(ui.how(PERSONAS.values()), unsafe_allow_html=True)
    st.markdown("<div class='calm'>One in six people in the world, about 1.3 billion (16 %), lives with a "
                "significant disability. Source: World Health Organization, 2023.</div>", unsafe_allow_html=True)
    st.markdown("<div class='calm'>Each visitor gets only what they can perceive. Claude plays the visitor, a real "
                "browser does the clicks, and axe-core names the WCAG criterion that stopped them.</div>"
                "<div class='calm'>On 90 test cases with a known answer, 87 verdicts were correct (97 %), measured on "
                "version 1.0.0.</div>"
                "<div class='calm'>This is a simulation, not a replacement for real users. Forms on real sites are "
                "never sent. CAPTCHAs and bot walls are never bypassed.</div>", unsafe_allow_html=True)


# ------------------------------------------------------------------------------------------------ page
if state.screen == "home":  # the header sits on the dark hero
    st.markdown("<style>.st-key-top button p {color: #fff !important}"
                ".st-key-top button:hover p {color: #cfe0d9 !important}</style>", unsafe_allow_html=True)
header()
{"home": home, "live": live_screen, "report": report_screen, "method": method_screen}[state.screen]()
