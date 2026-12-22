"""AccessTwin web interface. Run:  python -m streamlit run app.py"""

import os
import queue
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import streamlit as st
import streamlit.components.v1 as components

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

st.set_page_config(page_title="AccessTwin", page_icon="♿", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

state = st.session_state
PERSONAS = {k: cls() for k, cls in ALL.items()}
DEMO = "http://127.0.0.1:5001"
EXAMPLES = {
    "🏦 BrokenBank, broken": (f"{DEMO}/broken", "Create an account", "Welcome"),
    "🏦 BrokenBank, fixed": (f"{DEMO}/fixed", "Create an account", "Welcome"),
    "🇬🇧 gov.uk": ("https://www.gov.uk", "Find the dates of the next UK bank holidays", ""),
    "🇨🇦 canada.ca": ("https://www.canada.ca/en.html", "Find how to apply for a Canadian passport", ""),
}
for k, v in {"gifs": {}, "timing": {}, "url": EXAMPLES["🏦 BrokenBank, broken"][0], "task": "Create an account",
             "success": "Welcome"}.items():
    state.setdefault(k, v)

# A click anywhere while a test runs restarts this script: the old test can no longer show anything, so stop it.
if state.get("running"):
    state.stop_event.set()
    state.running = False
    state.notice = "The test was stopped. Its visitors close their browsers within a few seconds."


def has_key():
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def friendly(error):
    """A sentence a person can act on, never a stack trace."""
    text = f"{type(error).__name__}: {error}"
    if "api_key" in text.lower() or "Authentication" in text:
        return "The Claude API key is missing or not valid. Check the .env file, or choose 'Offline rules' in Settings."
    if "Executable doesn't exist" in text or "playwright install" in text:
        return "Chromium is not installed for Playwright. Run: python -m playwright install chromium"
    if "ERR_NAME_NOT_RESOLVED" in text or "ERR_INTERNET_DISCONNECTED" in text:
        return "This address could not be found. Check it is spelled right and that the computer is online."
    if "ERR_CONNECTION_REFUSED" in text:
        return "Nothing answers at this address. If it is a local site, start it first."
    if "Overloaded" in text or "RateLimit" in text or "529" in text:
        return "The Claude API is busy right now. Wait a minute and run the test again."
    return f"Something went wrong during this visit ({type(error).__name__}). The other visitors are not affected."


def error_visit(key, error):
    v = runner.Visit(persona=ALL[key]())
    v.status, v.reason = "error", friendly(error)
    return v


def card(slot, key, s="", detail=""):
    slot.markdown(ui.visitor_card(PERSONAS[key], s, detail), unsafe_allow_html=True)


def gif(goal, visit, tag):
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
            st.error("The BrokenBank demo could not start: port 5001 is used by another program.")
            st.stop()


def run_live(url, goal, keys, brain, success="", label=""):
    """All visitors at once, one browser each, in a grid that follows every visit live:
    what each visitor perceives, what they think and do, and their status."""
    ensure_demo(url)
    stop = state.stop_event = threading.Event()
    state.running = True
    area = st.empty()
    with area.container():
        banner = st.empty()
        st.button("■ Stop the test", key=f"stop-{label}-{goal}", help="Stops every visitor after their current step.")
        slots = {}
        for row in range(0, len(keys), 2):
            for col, k in zip(st.columns(2), keys[row:row + 2]):
                slots[k] = (col.empty(), col.empty(), col.empty())
                st.write("")
    for k in keys:
        head, screen, foot = slots[k]
        head.markdown(ui.live_head(PERSONAS[k], "run"), unsafe_allow_html=True)
        screen.markdown(ui.live_screen_placeholder(), unsafe_allow_html=True)
        foot.markdown(ui.live_foot(PERSONAS[k], "Opening the website…"), unsafe_allow_html=True)

    events = queue.Queue()
    started, visits = time.time(), {}
    pool = ThreadPoolExecutor(max_workers=len(keys))
    try:
        jobs = {pool.submit(runner.visit_alone, url, goal, k, brain, success, None,
                            lambda p, s: events.put((p, s)), stop): k for k in keys}
        while len(visits) < len(keys):
            banner.markdown(ui.live_banner(f"{label + ' · ' if label else ''}{len(keys) - len(visits)} visitors "
                                           f"working on “{goal}” · {time.time() - started:.0f} s", url),
                            unsafe_allow_html=True)
            latest = {}
            while not events.empty():
                p, step = events.get()
                latest[p.key] = (p, step)
            for k, (p, step) in latest.items():
                if k in visits:
                    continue
                head, screen, foot = slots[k]
                screen.image(replay.jpeg(replay.frame(p, step, 0).crop((0, 0, replay.W, 540)), width=640),
                             use_container_width=True)
                foot.markdown(ui.live_foot(p, step.thought, f"{step.action_text} → {step.outcome}", step.number,
                                           config.MAX_STEPS), unsafe_allow_html=True)
            for job, k in jobs.items():
                if k in visits or not job.done():
                    continue
                try:
                    v = job.result()
                except Exception as e:  # one visitor's failure must not end the others' visits
                    v = error_visit(k, e)
                visits[k] = v
                head, screen, foot = slots[k]
                head.markdown(ui.live_head(v.persona, ui.state_of(v)), unsafe_allow_html=True)
                if v.steps:
                    screen.image(replay.jpeg(replay.verdict_frame(v, goal).crop((0, 200, replay.W, 740)), width=640),
                                 use_container_width=True)
                foot.markdown(ui.live_foot(v.persona, v.reason), unsafe_allow_html=True)
            time.sleep(0.25)
    finally:
        if len(visits) < len(keys):
            stop.set()
        pool.shutdown(wait=False)
    state.running = False
    state.timing[goal] = state.timing.get(goal, 0) + time.time() - started
    area.empty()
    return [visits[k] for k in keys]


def barriers_by_criterion(visits):
    """{criterion: [(issue, places, [persona, ...]), ...]}: one row per barrier, with every visitor it blocked."""
    rows = {}
    for v in visits:
        for issue, count in report.main_issues(v):
            crit = (issue.wcag or "").split(",")[0].strip()
            key = (crit, issue.rule)
            if key not in rows:
                rows[key] = [issue, count, []]
            rows[key][1] = max(rows[key][1], count)
            rows[key][2].append(v.persona)
    out = {}
    for (crit, _), (issue, count, who) in sorted(rows.items(), key=lambda kv: (-len(kv[1][2]), kv[0][0])):
        out.setdefault(crit, []).append((issue, count, who))
    return out


def summary_metrics(results):
    visits = [v for vs in results.values() for v in vs]
    ok = sum(report.score(vs)[0] for vs in results.values())
    total = sum(report.score(vs)[1] for vs in results.values())
    found = [i for v in visits for i, _ in report.main_issues(v)]
    criteria = {c.strip() for i in found for c in i.wcag.split(",") if c.strip()}
    tokens = sum(v.usage.get("input_tokens", 0) + v.usage.get("output_tokens", 0) for v in visits)
    seconds = sum(state.timing.get(g, 0) for g in results)
    return ui.metrics([
        (f"{ok}/{total}", "journeys completed"),
        (len({i.rule for i in found}), "kinds of barrier found"),
        (len(criteria), "WCAG criteria failed"),
        (f"{seconds:.0f} s" if seconds else "–", f"{sum(len(v.steps) for v in visits)} steps in all"),
        (f"{tokens / 1000:.0f}k" if tokens else "0", "AI tokens used"),
    ])


def show_barriers(visits, tag):
    groups = barriers_by_criterion(visits)
    if not groups:
        return
    st.markdown("#### Barriers found, by WCAG criterion")
    for crit, rows in groups.items():
        st.markdown(ui.criterion_box(crit, rows), unsafe_allow_html=True)
        for issue, _, _ in rows:
            if issue.snippet:
                with st.expander(f"Code to fix: {issue.title}"):
                    st.code(issue.snippet, language="html")


def show_visits(goal, visits, tag):
    st.markdown("#### Watch each visit")
    tabs = st.tabs([f"{v.persona.emoji} {v.persona.name}" for v in visits])
    for t, v in zip(tabs, visits):
        with t:
            left, right = st.columns([3, 2])
            with left:
                if v.steps:
                    data = gif(goal, v, tag)
                    st.image(data, caption=f"Replay of {v.persona.name}'s visit", use_container_width=True)
                    st.download_button("Download this replay", data, f"accesstwin-{v.persona.key}.gif",
                                       mime="image/gif", key=f"g-{tag}-{goal}-{v.persona.key}")
            with right:
                st.markdown(ui.badge(ui.state_of(v)), unsafe_allow_html=True)
                st.markdown(f"**{v.persona.name}:** {v.reason}")
                for issue, count in report.main_issues(v):
                    where = f" ({count} places)" if count > 1 else ""
                    st.markdown(f"- **{issue.title}**{where} · WCAG {issue.wcag}")
                with st.expander(f"Every step ({report.steps_text(v)})"):
                    for s in v.steps:
                        st.markdown(f"**{s.number}.** {s.thought}  \n`{s.action_text}` → {s.outcome}")


def show_results(url, results, tag):
    st.markdown(summary_metrics(results), unsafe_allow_html=True)
    for goal, visits in results.items():
        ok, total = report.score(visits)
        st.markdown(ui.score_card(ok, total, goal), unsafe_allow_html=True)
        for col, v in zip(st.columns(len(visits)), visits):
            card(col, v.persona.key, ui.state_of(v), v.reason)
        st.write("")
        show_barriers(visits, tag)
        show_visits(goal, visits, tag)
        st.divider()
    a, b = st.columns(2)
    a.download_button("⬇️ Download the full report (HTML)", html_report.as_html(url, results),
                      "accesstwin-report.html", mime="text/html", use_container_width=True, key=f"h-{tag}")
    md = "\n\n".join(report.as_markdown(url, g, vs) for g, vs in results.items())
    b.download_button("⬇️ Download as Markdown", md, "accesstwin-report.md", use_container_width=True,
                      key=f"m-{tag}")


def run_compare(before, after, task, success, brain):
    out = {}
    for label, page_url in (("BEFORE", before), ("AFTER", after)):
        out[label] = run_live(page_url, task, list(PERSONAS), brain, success, label)
    state.compare = (task, out, before, after)
    state.gifs = {k: v for k, v in state.gifs.items() if k[0] not in ("BEFORE", "AFTER")}


def show_compare(tag):
    task, out, before, after = state.compare
    b_ok, total = report.score(out["BEFORE"])
    a_ok, _ = report.score(out["AFTER"])
    st.markdown(ui.delta(b_ok, a_ok, total), unsafe_allow_html=True)
    for col, label, color, page_url in zip(st.columns(2), ("BEFORE", "AFTER"), (ui.RED, ui.GREEN), (before, after)):
        with col:
            st.markdown(ui.side_label(f"{label} · {page_url}", color), unsafe_allow_html=True)
            ok, n = report.score(out[label])
            st.markdown(ui.score_card(ok, n, task), unsafe_allow_html=True)
            for v in out[label]:
                card(st, v.persona.key, ui.state_of(v), v.reason)
                st.write("")
    show_barriers(out["BEFORE"], f"{tag}-before")
    st.markdown("#### Watch one visitor on both pages")
    who = st.radio("Visitor", list(PERSONAS), horizontal=True, key=f"who-{tag}",
                   format_func=lambda k: f"{PERSONAS[k].emoji} {PERSONAS[k].name}")
    for col, label in zip(st.columns(2), ("BEFORE", "AFTER")):
        v = next(v for v in out[label] if v.persona.key == who)
        if v.steps:
            col.image(gif(task, v, label), caption=f"{label}: {v.persona.name}", use_container_width=True)


def scroll_to(anchor):
    """Bring the section the visitor needs now into view (the page would otherwise stay on the form)."""
    components.html(f"<script>setTimeout(() => window.parent.document.getElementById('{anchor}')"
                    f"?.scrollIntoView({{behavior: 'smooth', block: 'start'}}), 350)</script>", height=0)


def use_example(name):
    state.url, state.task, state.success = EXAMPLES[name]
    state.mode = "own"


# ------------------------------------------------------------------------------------------------ page
st.markdown(ui.hero(PERSONAS.values()), unsafe_allow_html=True)
stepper = st.empty()
stepper.markdown(ui.stepper(3 if state.get("test") or state.get("demo") else 1), unsafe_allow_html=True)
if state.get("notice"):
    st.info(state.pop("notice"))

test_tab, compare_tab, how_tab = st.tabs(["🔍 Test a website", "⚖️ Before / after", "💡 How it works"])

with test_tab:
    d1, d2 = st.columns([3, 1], vertical_alignment="center")
    d1.markdown(ui.demo_box(), unsafe_allow_html=True)
    demo = d2.button("▶ Try the demo", type="primary", use_container_width=True,
                     help="Starts the BrokenBank demo site and runs the four visitors on its broken and fixed pages.")

    st.markdown(ui.section(1, "Choose a site and a task",
                           "Start from an example, or type any public address. On real websites safe mode is on: "
                           "forms are stopped before they are sent."), unsafe_allow_html=True)
    for col, name in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        col.button(name, key=f"ex-{name}", on_click=use_example, args=(name,), use_container_width=True)
    url = st.text_input("Website address", key="url", placeholder="https://www.example.org",
                        help="A public page, or a local one such as http://127.0.0.1:5001/broken")
    mode = st.radio("What should the visitors do?", ["own", "auto"], horizontal=True, key="mode",
                    format_func=lambda m: "A task I choose" if m == "own" else "Find the important tasks for me")
    if mode == "own":
        c1, c2 = st.columns(2)
        task = c1.text_input("Task", key="task", help="Say exactly what to do: 'Find the contact form' is not the "
                                                      "same as 'Send a message with the contact form'.")
        success = c2.text_input("Text that proves it worked (optional)", key="success",
                                help="If this text appears on the page, the task is done. Leave empty for "
                                     "'find information' tasks: the visitor must then quote the page.")
    else:
        n_tasks = st.slider("How many tasks", 1, 4, 2)
    st.markdown("**Who visits?**")
    chosen = [k for k, col in zip(PERSONAS, st.columns(len(PERSONAS)))
              if (card(col, k), col.checkbox(f"Include {PERSONAS[k].name}", True, key=f"use-{k}"))[1]]
    with st.expander("Settings"):
        brain = st.radio("Visitor brain", ["claude", "offline"], index=0 if has_key() else 1, horizontal=True,
                         key="brain", format_func=lambda m: "Claude AI role-play" if m == "claude"
                         else "Offline rules (no key, BrokenBank only)")
        st.caption("The four visitors run side by side, each in their own browser.")

    if mode == "auto":
        if st.button("Find the important tasks", use_container_width=True):
            with st.spinner("Reading the website…"):
                try:
                    state.tasks = runner.discover_tasks(url, n_tasks, brain)
                except Exception as e:
                    st.error(friendly(e))
        picked = [t.goal for t in state.get("tasks", []) if st.checkbox(t.goal, True, help=t.why)]
        go = st.button("▶ Run the test", type="primary", use_container_width=True, disabled=not (picked and chosen))
    else:
        go = st.button("▶ Run the test", type="primary", use_container_width=True,
                       disabled=not (chosen and task.strip() and url.strip()))

    if go or demo:
        stepper.markdown(ui.stepper(2), unsafe_allow_html=True)
        st.markdown(ui.section(2, "Watch the visitors live",
                               "Each screen shows the page as that visitor perceives it: blurred for George, "
                               "the click point for Mike, the keyboard focus for Sarah.", "live"),
                    unsafe_allow_html=True)
        scroll_to("live")
        state.timing = {}
        try:
            if demo:
                state.pop("test", None)
                run_compare(f"{DEMO}/broken", f"{DEMO}/fixed", "Create an account", "Welcome",
                            state.get("brain", "claude" if has_key() else "offline"))
                state.demo = True
            else:
                state.pop("demo", None)
                goals = [task] if mode == "own" else picked
                results = {g: run_live(url, g, chosen, brain, success if mode == "own" else "") for g in goals}
                state.test = (url, results)
                state.gifs = {k: v for k, v in state.gifs.items() if k[0] != "test"}
        except Exception as e:
            state.running = False
            st.error(friendly(e))
            st.stop()
        state.scroll = True
        st.rerun()

    if state.pop("scroll", False):
        scroll_to("report")
    if state.get("demo") and state.get("compare"):
        st.markdown(ui.section(3, "The report: BrokenBank before and after the fix", anchor="report"),
                    unsafe_allow_html=True)
        show_compare("demo")
    elif state.get("test"):
        st.markdown(ui.section(3, "Your report", "Every barrier, the WCAG criterion it breaks, who it blocks, "
                                                 "and the code to fix it.", "report"), unsafe_allow_html=True)
        show_results(*state.test, "test")

with compare_tab:
    st.markdown(ui.section("⚖", "Prove that a fix works",
                           "Run the same visitors on the broken and the fixed version of a page."),
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    before = c1.text_input("Before (current page)", f"{DEMO}/broken")
    after = c2.text_input("After (fixed page)", f"{DEMO}/fixed")
    c3, c4 = st.columns(2)
    ctask = c3.text_input("Task ", "Create an account")
    csuccess = c4.text_input("Text that proves it worked ", "Welcome")
    if st.button("▶ Compare before and after", type="primary", use_container_width=True):
        state.timing = {}
        try:
            run_compare(before, after, ctask, csuccess, state.get("brain", "claude" if has_key() else "offline"))
            state.pop("demo", None)
        except Exception as e:
            state.running = False
            st.error(friendly(e))
            st.stop()
        st.rerun()
    if state.get("compare"):
        show_compare("cmp")

with how_tab:
    st.markdown("""
#### Automated checkers read the code. AccessTwin *uses* the site.

1. **Perceive.** Each visitor gets only what they can perceive: Sarah hears the accessibility tree,
   George sees a blurred screenshot where pale text disappears, Mike sees the page but his clicks drift,
   Emma reads the text.
2. **Decide.** Claude role-plays the visitor and chooses the next move: press Tab, click, type, scroll,
   or give up.
3. **Act.** Playwright does it in a real Chromium browser, with the visitor's limits. The four visitors run
   side by side, each in their own browser.
4. **Explain.** When a visitor gets stuck, AccessTwin audits that exact page (axe-core + its own checks)
   and tells you the WCAG rule and the fix.

**Safe on real websites:** safe mode stops every form before it is sent, and bot-protection pages and
CAPTCHAs are reported, never bypassed. **In your pipeline:** `pip install` it and use the GitHub Action to
fail a build when visitors get stuck.
""")
    st.markdown("#### The four visitors and the standards they test")
    st.markdown(ui.how_table(PERSONAS.values()), unsafe_allow_html=True)
    st.markdown("")
    st.markdown("**Verdicts need proof.** A success on a 'find information' task must quote the page; a block "
                "must be explained by a barrier found for that visitor on the page where they stopped, otherwise "
                "it is reported as *stuck, cause unclear*. Measured on cases with a known answer: 97 % of verdicts "
                "are correct (see the benchmark in the README).")
    st.caption("A visitor who gets stuck is a strong signal, not a legal audit: confirm with real users.")
