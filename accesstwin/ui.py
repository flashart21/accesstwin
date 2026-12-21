"""Look of the Streamlit app: styles and small HTML pieces, kept in Python."""

from html import escape

INK, SUN, GREEN, RED, MUTED = "#13203b", "#f5a623", "#137a3a", "#c62828", "#5b6782"

COLORS = {"sarah": "#6c5ce7", "george": "#0984e3", "mike": "#e17055", "emma": "#00a383"}
TESTS = {
    "sarah": "Keyboard only, screen reader: buttons need names, everything must be reachable with Tab.",
    "george": "Blurred screen, pale text disappears: labels must be dark enough to read.",
    "mike": "Clicks land a few pixels off: small boxes and links get missed.",
    "emma": "Reads simple words only: error messages must say what to do.",
}

# The WCAG 2.2 success criteria each visitor puts to the test (the audit rules behind them are in audit.RELEVANT).
WCAG = {
    "sarah": ["1.1.1 Non-text content", "1.3.1 Info and relationships", "2.1.1 Keyboard", "4.1.2 Name, role, value"],
    "george": ["1.4.3 Contrast (minimum)", "1.4.1 Use of color", "1.4.4 Resize text"],
    "mike": ["2.5.8 Target size (minimum)"],
    "emma": ["3.3.2 Labels or instructions", "3.3.3 Error suggestion", "1.1.1 Non-text content (CAPTCHA)"],
}
HOW = {
    "sarah": "Gets only the accessibility tree (what a screen reader announces) and the keyboard: Tab, Enter, "
             "Space, arrows, and the screen reader's list of links, buttons and fields.",
    "george": "Sees a blurred screenshot in which text below the WCAG contrast ratio disappears; never types "
              "into a box whose label he cannot read.",
    "mike": "Every click lands 7.5 to 11 px from where he aims, in a random direction: a 24 × 24 px target is "
            "always hit, a 9 × 9 px one never.",
    "emma": "Reads normally but gives up on jargon and technical error codes; writes dates the way she "
            "learned at school (day/month/year).",
}

CSS = f"""
<style>
#MainMenu, footer, header[data-testid="stHeader"] {{visibility: hidden; height: 0}}
.block-container {{padding-top: 1.2rem; max-width: 1180px}}
.stApp {{background: #f4f6fb}}
.hero {{background: linear-gradient(120deg, {INK} 0%, #24365e 100%); color: #fff; border-radius: 20px;
        padding: 34px 40px; margin-bottom: 22px}}
.hero h1 {{color: #fff !important; font-size: 44px; margin: 0; letter-spacing: -1px}}
.hero h1 span {{color: {SUN}}}
.hero p {{color: #c9d3e6; font-size: 19px; margin: 8px 0 0}}
.pill {{display: inline-block; background: #ffffff1a; color: #fff; border-radius: 99px; padding: 4px 12px;
        font-size: 13px; margin: 14px 8px 0 0}}
.vcard {{background: #fff; border-radius: 16px; padding: 18px; box-shadow: 0 2px 10px #13203b12;
         border-top: 5px solid var(--c); height: 100%}}
.vhead {{display: flex; align-items: center; gap: 12px}}
.avatar {{width: 52px; height: 52px; border-radius: 50%; background: var(--c); color: #fff; display: flex;
          align-items: center; justify-content: center; font-size: 26px; flex-shrink: 0}}
.vname {{font-weight: 700; font-size: 19px; color: {INK}}}
.vsum {{color: {MUTED}; font-size: 13px; line-height: 1.3}}
.vtest {{color: {INK}; font-size: 14px; margin-top: 12px; line-height: 1.4}}
.status {{margin-top: 12px; border-radius: 10px; padding: 10px 12px; font-size: 14px; line-height: 1.4}}
.s-wait {{background: #eef1f7; color: {MUTED}}}
.s-run {{background: #fff6e5; color: #8a5a00}}
.s-ok {{background: #e7f6ec; color: {GREEN}}}
.s-ko {{background: #fdecec; color: {RED}}}
.s-skip {{background: #eef1f7; color: {MUTED}}}
.s-unclear {{background: #fff6e5; color: #8a5a00}}
.status b {{display: block; font-size: 15px; margin-bottom: 2px}}
.score {{background: #fff; border-radius: 18px; padding: 22px 28px; box-shadow: 0 2px 10px #13203b12;
         display: flex; align-items: center; gap: 28px; margin: 8px 0 18px}}
.score .big {{font-size: 64px; font-weight: 800; line-height: 1}}
.score .lbl {{color: {MUTED}; font-size: 15px}}
.score .ttl {{font-size: 22px; font-weight: 700; color: {INK}}}
.issue {{background: #fff; border-left: 5px solid {SUN}; border-radius: 10px; padding: 12px 16px; margin: 8px 0}}
.issue .t {{font-weight: 700; color: {INK}}} .issue .w {{color: {MUTED}; font-size: 13px}}
.side {{text-align: center; font-weight: 800; letter-spacing: 2px; font-size: 14px; padding: 6px;
        border-radius: 8px; margin-bottom: 10px}}
button[data-testid="stBaseButton-primary"] {{background: {SUN}; border: 0; color: {INK};
        padding: 12px 0; border-radius: 12px}}
button[data-testid="stBaseButton-primary"] p {{font-weight: 700; font-size: 18px}}
button[data-testid="stBaseButton-primary"]:hover {{background: #ffb83d; color: {INK}}}
.vcard.intro {{min-height: 312px}}
.stTabs [data-baseweb="tab"] {{font-size: 16px; font-weight: 600}}
.chips {{margin-top: 10px}}
.chip {{display: inline-block; background: #13203b0d; color: {INK}; border-radius: 99px; padding: 2px 9px;
        font-size: 11.5px; margin: 3px 4px 0 0; font-weight: 600}}
.live {{background: {INK}; color: #fff; border-radius: 16px; padding: 14px 18px; margin: 6px 0 10px;
        display: flex; align-items: center; gap: 14px}}
.live .dot {{width: 12px; height: 12px; border-radius: 50%; background: #ff4d4f; box-shadow: 0 0 0 0 #ff4d4f88;
             animation: pulse 1.4s infinite}}
@keyframes pulse {{0% {{box-shadow: 0 0 0 0 #ff4d4f88}} 70% {{box-shadow: 0 0 0 12px #ff4d4f00}}
                   100% {{box-shadow: 0 0 0 0 #ff4d4f00}}}}
.live b {{color: {SUN}}} .live .u {{color: #c9d3e6; font-size: 13px}}
.log {{background: #fff; border-radius: 14px; padding: 10px 14px; box-shadow: 0 2px 10px #13203b12;
       max-height: 470px; overflow-y: auto}}
.log .row {{border-left: 3px solid var(--c); padding: 6px 10px; margin: 8px 0; font-size: 13.5px; line-height: 1.4}}
.log .row .n {{font-weight: 800; color: var(--c)}} .log .row .a {{color: {MUTED}; font-size: 12.5px}}
.log .row.last {{background: #fff6e5}}
.metrics {{display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin: 6px 0 16px}}
.metric {{background: #fff; border-radius: 14px; padding: 14px 16px; box-shadow: 0 2px 10px #13203b12}}
.metric .v {{font-size: 30px; font-weight: 800; color: {INK}; line-height: 1.1}}
.metric .l {{color: {MUTED}; font-size: 13px}}
table.how {{width: 100%; border-collapse: collapse; background: #fff; border-radius: 14px; overflow: hidden}}
table.how td, table.how th {{padding: 10px 12px; border-bottom: 1px solid #eef1f7; text-align: left;
        vertical-align: top; font-size: 14px}}
table.how th {{background: {INK}; color: #fff}}
</style>
"""


def hero():
    return ("<div class='hero'><h1>Access<span>Twin</span></h1>"
            "<p>Four AI visitors with disabilities use your website in a real browser, "
            "and show you exactly where they get stuck.</p>"
            "<span class='pill'>👁️ Blind</span><span class='pill'>👴 Low vision</span>"
            "<span class='pill'>✋ Hand tremor</span><span class='pill'>📖 Dyslexia</span>"
            "<span class='pill'>🛡️ Safe mode: nothing is ever submitted</span></div>")


def visitor_card(persona, state="", detail=""):
    """state: '' (intro), wait, run, ok, ko, skip"""
    c = COLORS.get(persona.key, SUN)
    titles = {"wait": "Waiting", "run": "Visiting now…", "ok": "✅ Succeeded", "ko": "❌ Blocked",
              "skip": "🚫 Not counted", "unclear": "❔ Stuck, cause unclear"}
    body = (f"<div class='status s-{state}'><b>{titles[state]}</b>{escape(detail)}</div>" if state
            else f"<div class='vtest'>{escape(TESTS.get(persona.key, ''))}</div>" + chips(persona.key))
    return (f"<div class='vcard{"" if state else " intro"}' style='--c:{c}'><div class='vhead'><div class='avatar'>{persona.emoji}</div>"
            f"<div><div class='vname'>{escape(persona.name)}</div><div class='vsum'>{escape(persona.summary)}</div>"
            f"</div></div>{body}</div>")


def state_of(visit):
    return {"success": "ok", "refused": "skip", "stuck": "unclear"}.get(visit.status, "ko")


def score_box(ok, total, title):
    color = GREEN if total and ok == total else RED if ok == 0 else SUN
    return (f"<div class='score'><div class='big' style='color:{color}'>{ok}/{total}</div>"
            f"<div><div class='ttl'>{escape(title)}</div><div class='lbl'>visitors completed the task</div></div></div>")


def issue_box(issue, count):
    where = f" · {count} places" if count > 1 else ""
    return (f"<div class='issue'><div class='t'>{escape(issue.title)}</div>"
            f"<div class='w'>WCAG {escape(issue.wcag)}{where}</div>Fix: {escape(issue.fix)}</div>")


def side_label(text, color):
    return f"<div class='side' style='background:{color}1f;color:{color}'>{text}</div>"


def chips(key):
    return "<div class='chips'>" + "".join(f"<span class='chip'>WCAG {escape(c)}</span>" for c in WCAG.get(key, [])) + "</div>"


def live_banner(persona, goal, url):
    return (f"<div class='live'><div class='dot'></div><div><b>LIVE</b> · {escape(persona.emoji)} "
            f"<b>{escape(persona.name)}</b> is visiting · task: {escape(goal)}"
            f"<div class='u'>{escape(url)}</div></div></div>")


def step_log(persona, steps):
    """The visit so far, newest first: thought, action and what happened."""
    c = COLORS.get(persona.key, SUN)
    rows = []
    for i, s in enumerate(reversed(steps)):
        rows.append(f"<div class='row{' last' if i == 0 else ''}' style='--c:{c}'><span class='n'>{s.number}.</span> "
                    f"{escape(s.thought)}<div class='a'>{escape(s.action_text)} → {escape(s.outcome[:160])}</div></div>")
    return f"<div class='log'>{''.join(rows) or 'Opening the website…'}</div>"


def metrics(items):
    """items: [(value, label), ...]"""
    return ("<div class='metrics'>" + "".join(f"<div class='metric'><div class='v'>{escape(str(v))}</div>"
                                              f"<div class='l'>{escape(l)}</div></div>" for v, l in items) + "</div>")


def how_table(personas):
    rows = "".join(f"<tr><td><b>{escape(p.emoji)} {escape(p.name)}</b><br><span class='vsum'>{escape(p.summary)}</span></td>"
                   f"<td>{escape(HOW.get(p.key, ''))}</td><td>{'<br>'.join(escape(c) for c in WCAG.get(p.key, []))}</td></tr>"
                   for p in personas)
    return ("<table class='how'><tr><th>Visitor</th><th>How AccessTwin simulates it</th><th>WCAG 2.2 criteria tested</th>"
            f"</tr>{rows}</table>")
