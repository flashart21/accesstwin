"""AccessTwin web interface. Run:  python -m streamlit run app.py"""

import os
import sys
import time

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

st.set_page_config(page_title="AccessTwin", page_icon="♿", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)
st.markdown(ui.hero(), unsafe_allow_html=True)

state = st.session_state
state.setdefault("gifs", {})
state.setdefault("timing", {})
PERSONAS = {k: cls() for k, cls in ALL.items()}


def card(slot, key, s="", detail=""):
    slot.markdown(ui.visitor_card(PERSONAS[key], s, detail), unsafe_allow_html=True)


def gif(goal, visit, tag):
    """Replays take a second to draw: draw each one once."""
    k = (tag, goal, visit.persona.key)
    if k not in state.gifs:
        state.gifs[k] = replay.make_gif(visit, goal)
    return state.gifs[k]


def run_live(url, goal, keys, brain, success=""):
    """Run the visitors one after the other and follow each visit live: what the visitor perceives,
    what they think and do at every step, and a card per visitor with their status."""
    slots = dict(zip(keys, (c.empty() for c in st.columns(len(keys)))))
    for k in keys:
        card(slots[k], k, "wait", "Will start after the others.")
    banner = st.empty()
    screen_col, log_col = st.columns([3, 2])
    screen, bar, log = screen_col.empty(), log_col.empty(), log_col.empty()
    visits, started = [], time.time()
    with runner.browser() as b:
        for k in keys:
            persona = PERSONAS[k]
            card(slots[k], k, "run", "Opening the website…")
            banner.markdown(ui.live_banner(persona, goal, url), unsafe_allow_html=True)
            bar.progress(0.0, text=f"{persona.name} · opening the website")
            log.markdown(ui.step_log(persona, []), unsafe_allow_html=True)
            seen = []

            def on_step(p, step, k=k):
                seen.append(step)
                card(slots[k], k, "run", f"Step {step.number}: {step.thought}")
                screen.image(replay.jpeg(replay.frame(p, step, 0)), use_container_width=True,
                             caption=f"What {p.name} perceives and does, live")
                bar.progress(min(step.number / config.MAX_STEPS, 1.0),
                             text=f"{p.name} · step {step.number} (stops at {config.MAX_STEPS})")
                log.markdown(ui.step_log(p, seen), unsafe_allow_html=True)

            v = runner.run_visit(b, url, goal, k, brain, success, on_step=on_step)
            card(slots[k], k, ui.state_of(v), v.reason)
            if v.steps:
                screen.image(replay.jpeg(replay.verdict_frame(v, goal)), use_container_width=True)
            visits.append(v)
    banner.empty(), bar.empty()
    state.timing[goal] = time.time() - started
    return visits


def summary_metrics(results):
    """Score, visitors blocked, barriers and WCAG criteria found, steps, time and tokens: one row."""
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
        (f"{seconds / 60:.1f} min" if seconds else "–", f"{sum(len(v.steps) for v in visits)} steps in all"),
        (f"{tokens / 1000:.0f}k" if tokens else "0", "AI tokens used"),
    ])


def show_results(url, results, tag):
    st.markdown(summary_metrics(results), unsafe_allow_html=True)
    for goal, visits in results.items():
        ok, total = report.score(visits)
        st.markdown(ui.score_box(ok, total, goal), unsafe_allow_html=True)
        for col, v in zip(st.columns(len(visits)), visits):
            card(col, v.persona.key, ui.state_of(v), v.reason)
        st.write("")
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
                    issues = report.main_issues(v)
                    if v.status == "success":
                        st.success(f"{v.persona.name} finished the task in {report.steps_text(v)}.")
                    elif v.status == "refused":
                        st.info(v.reason)
                    else:
                        st.markdown("#### What blocked " + v.persona.name)
                        if not issues:
                            st.caption("No automatic rule matched: read the replay to see where it went wrong.")
                    for issue, count in issues:
                        st.markdown(ui.issue_box(issue, count), unsafe_allow_html=True)
                        with st.expander("The code to fix"):
                            st.code(issue.snippet, language="html")
                    with st.expander(f"Every step ({report.steps_text(v)})"):
                        for s in v.steps:
                            st.markdown(f"**{s.number}.** {s.thought}  \n`{s.action_text}` → {s.outcome}")
        st.divider()
    a, b = st.columns(2)
    a.download_button("⬇️ Download the full report (HTML)", html_report.as_html(url, results),
                      "accesstwin-report.html", mime="text/html", use_container_width=True, key=f"h-{tag}")
    md = "\n\n".join(report.as_markdown(url, g, vs) for g, vs in results.items())
    b.download_button("⬇️ Download as Markdown", md, "accesstwin-report.md", use_container_width=True,
                      key=f"m-{tag}")


test_tab, compare_tab, how_tab = st.tabs(["🔍 Test a website", "⚖️ Before / after", "💡 How it works"])

with test_tab:
    url = st.text_input("Website address", "http://127.0.0.1:5001/broken",
                        placeholder="https://www.example.org")
    mode = st.radio("What should the visitors do?", ["own", "auto"], horizontal=True,
                    format_func=lambda m: "A task I choose" if m == "own" else "Find the important tasks for me")
    if mode == "own":
        c1, c2 = st.columns(2)
        task = c1.text_input("Task", "Create an account")
        success = c2.text_input("Text that proves it worked (optional)", "Welcome")
    else:
        n_tasks = st.slider("How many tasks", 1, 4, 2)
    st.markdown("**Who visits?**")
    chosen = [k for k, col in zip(PERSONAS, st.columns(len(PERSONAS)))
              if (card(col, k), col.checkbox(f"Include {PERSONAS[k].name}", True, key=f"use-{k}"))[1]]
    with st.expander("Settings"):
        has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
        brain = st.radio("Visitor brain", ["claude", "offline"], index=0 if has_key else 1, horizontal=True,
                         format_func=lambda m: "Claude AI role-play" if m == "claude" else "Offline rules (no key)")
        st.caption("On real websites, safe mode stops every form before it is sent: nothing is submitted.")

    if mode == "auto":
        if st.button("1 · Find the important tasks", use_container_width=True):
            with st.spinner("Reading the website…"):
                state.tasks = runner.discover_tasks(url, n_tasks, brain)
        picked = [t.goal for t in state.get("tasks", []) if st.checkbox(t.goal, True, help=t.why)]
        go = st.button("2 · Run the test", type="primary", use_container_width=True, disabled=not (picked and chosen))
    else:
        go = st.button("▶ Run the test", type="primary", use_container_width=True, disabled=not chosen)

    if go:
        goals = [task] if mode == "own" else picked
        results = {}
        for i, goal in enumerate(goals, 1):
            st.markdown(f"### Visiting now · task {i}/{len(goals)}: {goal}")
            results[goal] = run_live(url, goal, chosen, brain, success if mode == "own" else "")
        state.test = (url, results)
        state.gifs = {k: v for k, v in state.gifs.items() if k[0] != "test"}
        st.rerun()
    if state.get("test"):
        st.markdown("## Results")
        show_results(*state.test, "test")

with compare_tab:
    st.markdown("Run the same visitors on the **broken** and the **fixed** version of a page. "
                "This is how you prove a fix works.")
    c1, c2 = st.columns(2)
    before = c1.text_input("Before (current page)", "http://127.0.0.1:5001/broken")
    after = c2.text_input("After (fixed page)", "http://127.0.0.1:5001/fixed")
    c3, c4 = st.columns(2)
    ctask = c3.text_input("Task ", "Create an account")
    csuccess = c4.text_input("Text that proves it worked ", "Welcome")
    cbrain = "claude" if os.getenv("ANTHROPIC_API_KEY") else "offline"
    if st.button("▶ Compare before and after", type="primary", use_container_width=True):
        out = {}
        for label, page_url in (("BEFORE", before), ("AFTER", after)):
            st.markdown(f"### {label}: {page_url}")
            out[label] = run_live(page_url, ctask, list(PERSONAS), cbrain, csuccess)
        state.compare = (ctask, out)
        state.gifs = {k: v for k, v in state.gifs.items() if k[0] not in ("BEFORE", "AFTER")}
        st.rerun()
    if state.get("compare"):
        ctask, out = state.compare
        cols = st.columns(2)
        for col, label, color in zip(cols, ("BEFORE", "AFTER"), (ui.RED, ui.GREEN)):
            with col:
                st.markdown(ui.side_label(label, color), unsafe_allow_html=True)
                ok, total = report.score(out[label])
                st.markdown(ui.score_box(ok, total, ctask), unsafe_allow_html=True)
                for v in out[label]:
                    card(st, v.persona.key, ui.state_of(v), v.reason)
                    st.write("")
        st.markdown("#### Watch one visitor on both pages")
        who = st.radio("Visitor", list(PERSONAS), horizontal=True,
                       format_func=lambda k: f"{PERSONAS[k].emoji} {PERSONAS[k].name}")
        for col, label in zip(st.columns(2), ("BEFORE", "AFTER")):
            v = next(v for v in out[label] if v.persona.key == who)
            if v.steps:
                col.image(gif(ctask, v, label), caption=f"{label}: {v.persona.name}", use_container_width=True)

with how_tab:
    st.markdown("""
#### Automated checkers read the code. AccessTwin *uses* the site.

1. **Perceive.** Each visitor gets only what they can perceive: Sarah hears the accessibility tree,
   George sees a blurred screenshot where pale text disappears, Mike sees the page but his clicks drift,
   Emma reads the text.
2. **Decide.** Claude role-plays the visitor and chooses the next move: press Tab, click, type, scroll,
   or give up.
3. **Act.** Playwright does it in a real Chromium browser, with the visitor's limits.
4. **Explain.** When a visitor gets stuck, AccessTwin audits that exact page (axe-core + its own checks)
   and tells you the WCAG rule and the fix.

**Safe on real websites:** safe mode stops every form before it is sent, and bot-protection pages are
reported, never bypassed. **In your pipeline:** `pip install` it and use the GitHub Action to fail a build
when visitors get stuck.
""")
    st.markdown("#### The four visitors and the standards they test")
    st.markdown(ui.how_table(PERSONAS.values()), unsafe_allow_html=True)
    st.markdown("")
    st.markdown("**Verdicts need proof.** A success on a 'find information' task must quote the page; a block "
                "must be explained by a barrier found for that visitor on the page where they stopped, otherwise "
                "it is reported as *stuck, cause unclear*. Measured on cases with a known answer: 97 % of verdicts "
                "are correct (see the benchmark in the README).")
    st.caption("A visitor who gets stuck is a strong signal, not a legal audit: confirm with real users.")
