"""AccessTwin web interface. Run:  streamlit run app.py"""

import os

import streamlit as st

from accesstwin import report, runner
from accesstwin.personas import ALL

st.set_page_config(page_title="AccessTwin", page_icon="♿", layout="wide")
st.title("♿ AccessTwin")
st.caption("Virtual visitors with disabilities test your website, before real people get stuck.")

with st.sidebar:
    st.header("Test settings")
    url = st.text_input("Website address", "http://127.0.0.1:5001/broken")
    task = st.text_input("What should the visitors do?", "Create an account")
    success = st.text_input("Text that proves the task is done", "Welcome")
    chosen = st.multiselect("Visitors", list(ALL), default=list(ALL),
                            format_func=lambda k: f"{ALL[k].emoji} {ALL[k].name}, {ALL[k].summary}")
    has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
    mode = st.radio("Visitor brain", ["claude", "offline"], index=0 if has_key else 1,
                    format_func=lambda m: "Claude (AI role-play)" if m == "claude" else "Offline rules (no API key)")
    go = st.button("Run the test", type="primary", use_container_width=True)

if not go:
    st.info("Choose a website and a task, then press **Run the test**. "
            "Start the demo site with `python -m demo_site.brokenbank`.")
    st.stop()

live = st.empty()
log = []


def on_step(persona, step):
    log.append(f"{persona.emoji} **{persona.name}** {step.number}. {step.thought} → _{step.outcome}_")
    live.markdown("\n\n".join(log[-6:]))


with st.spinner("The visitors are trying your website..."):
    visits = runner.run_all(url, task, chosen, mode, success, on_step=on_step)
live.empty()

ok, total = report.score(visits)
st.metric("Visitors who succeeded", f"{ok} / {total}")

cols = st.columns(len(visits))
for col, v in zip(cols, visits):
    p = v.persona
    with col:
        st.subheader(f"{p.emoji} {p.name}")
        st.caption(p.summary)
        (st.success if v.status == "success" else st.error)(report.LABEL.get(v.status, v.status))
        st.write(v.reason)
        if v.blocked_step and v.blocked_step.screenshot:
            st.image(v.blocked_step.screenshot, caption=f"Where {p.name} stopped (step {v.blocked_step.number})")

st.divider()
for v in visits:
    p = v.persona
    with st.expander(f"{p.emoji} {p.name}: {len(v.steps)} steps, {report.LABEL.get(v.status, v.status)}"):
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

st.download_button("Download the report (Markdown)", report.as_markdown(url, task, visits), "accesstwin-report.md")
