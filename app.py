"""AccessTwin web interface. Run:  python -m streamlit run app.py"""

import os

import streamlit as st

from accesstwin import replay, report, runner
from accesstwin.personas import ALL

st.set_page_config(page_title="AccessTwin", page_icon="♿", layout="wide")
st.title("♿ AccessTwin")
st.caption("Virtual visitors with disabilities test your website, before real people get stuck.")

with st.sidebar:
    st.header("Test settings")
    url = st.text_input("Website address", "http://127.0.0.1:5001/broken")
    mode = st.radio("What should the visitors do?", ["auto", "own"], index=1,
                    format_func=lambda m: "Find the important tasks for me" if m == "auto" else "A task I choose")
    if mode == "own":
        task = st.text_input("Task", "Create an account")
        success = st.text_input("Text that proves the task is done (optional)", "Welcome")
    else:
        n_tasks = st.slider("How many tasks", 1, 5, 3)
    chosen = st.multiselect("Visitors", list(ALL), default=list(ALL),
                            format_func=lambda k: f"{ALL[k].emoji} {ALL[k].name}, {ALL[k].summary}")
    has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
    brain = st.radio("Visitor brain", ["claude", "offline"], index=0 if has_key else 1,
                     format_func=lambda m: "Claude (AI role-play)" if m == "claude" else "Offline rules (no API key)")
    if mode == "auto" and st.button("1. Find tasks", use_container_width=True):
        with st.spinner("Reading the website..."):
            st.session_state.tasks = runner.discover_tasks(url, n_tasks, brain)
    picked = []
    if mode == "auto" and st.session_state.get("tasks"):
        st.write("Tasks to test:")
        picked = [t.goal for t in st.session_state.tasks if st.checkbox(t.goal, value=True, help=t.why)]
    go = st.button("Run the test" if mode == "own" else "2. Run the test", type="primary", use_container_width=True,
                   disabled=mode == "auto" and not picked)
    st.caption("On real websites, safe mode stops every form before it is sent: nothing is submitted.")


def show_visits(visits, goal, key):
    ok, total = report.score(visits)
    st.metric("Visitors who succeeded", f"{ok} / {total}")
    cols = st.columns(len(visits))
    for col, v in zip(cols, visits):
        p = v.persona
        with col:
            st.subheader(f"{p.emoji} {p.name}")
            st.caption(p.summary)
            show = {"success": st.success, "refused": st.warning}.get(v.status, st.error)
            show(report.LABEL.get(v.status, v.status))
            st.write(v.reason)
            if v.steps:
                gif = replay.make_gif(v, goal)
                st.image(gif, caption=f"Replay: {p.name}'s visit, step by step")
                st.download_button("Download replay (GIF)", gif, f"accesstwin-{key}-{p.key}.gif",
                                   mime="image/gif", key=f"gif-{key}-{p.key}")
    for v in visits:
        p = v.persona
        with st.expander(f"{p.emoji} {p.name}: {report.steps_text(v)}, {report.LABEL.get(v.status, v.status)}"):
            for issue, count in report.main_issues(v):
                where = f" ({count} places)" if count > 1 else ""
                st.markdown(f"**{issue.title}**{where}  \nFix: {issue.fix}  \n_WCAG {issue.wcag}_")
                st.code(issue.snippet, language="html")
            for s in v.steps:
                st.markdown(f"**{s.number}.** {s.thought}  \n`{s.action_text}` → {s.outcome}")
                if s.screenshot:
                    st.image(s.screenshot, width=420)
            if v.usage.get("input_tokens"):
                st.caption(f"Tokens used: {v.usage['input_tokens']} in, {v.usage['output_tokens']} out")
    st.download_button("Download this report (Markdown)", report.as_markdown(url, goal, visits),
                       f"accesstwin-report-{key}.md", key=f"dl-{key}")


if not go:
    st.info("Enter a website, choose what the visitors should do, then run the test. "
            "Demo site: `python -m demo_site.brokenbank`.")
    st.stop()

live = st.empty()
log = []


def on_step(persona, step):
    log.append(f"{persona.emoji} **{persona.name}** {step.number}. {step.thought} → _{step.outcome}_")
    live.markdown("\n\n".join(log[-6:]))


with st.spinner("The visitors are trying your website..."):
    if mode == "own":
        results = {task: runner.run_all(url, task, chosen, brain, success, on_step=on_step)}
    else:
        results = runner.run_tasks(url, picked, chosen, brain, on_step=on_step)
live.empty()

if len(results) > 1:
    done = sum(report.score(vs)[0] for vs in results.values())
    total = sum(report.score(vs)[1] for vs in results.values())
    st.metric("Journeys completed", f"{done} / {total}")
for i, (goal, visits) in enumerate(results.items()):
    st.header(f"Task: {goal}")
    show_visits(visits, goal, i)
    st.divider()
