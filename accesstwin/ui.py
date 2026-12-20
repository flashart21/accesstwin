"""Look of the Streamlit app: styles and small HTML pieces, kept in Python."""

from html import escape

INK, SUN, GREEN, RED, MUTED = "#13203b", "#f5a623", "#137a3a", "#c62828", "#5b6782"

COLORS = {"fatima": "#6c5ce7", "jean": "#0984e3", "karim": "#e17055", "lina": "#00a383"}
TESTS = {
    "fatima": "Keyboard only, screen reader: buttons need names, everything must be reachable with Tab.",
    "jean": "Blurred screen, pale text disappears: labels must be dark enough to read.",
    "karim": "Clicks land a few pixels off: small boxes and links get missed.",
    "lina": "Reads simple words only: error messages must say what to do.",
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
.vcard.intro {{min-height: 225px}}
.stTabs [data-baseweb="tab"] {{font-size: 16px; font-weight: 600}}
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
            else f"<div class='vtest'>{escape(TESTS.get(persona.key, ''))}</div>")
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
