"""Look of the Streamlit app: styles, animations and small HTML pieces, all kept in Python."""

from html import escape

INK, INK2, SUN, GREEN, RED, MUTED, LINE = "#13203b", "#24365e", "#f5a623", "#137a3a", "#c62828", "#5b6782", "#e6eaf2"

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
TITLES = {"wait": "Waiting", "run": "Visiting now", "ok": "Succeeded", "ko": "Blocked", "skip": "Not counted",
          "unclear": "Stuck, cause unclear", "stop": "Stopped"}
ICONS = {"wait": "⏳", "run": "●", "ok": "✓", "ko": "✕", "skip": "⦸", "unclear": "?", "stop": "■"}

CSS = f"""
<style>
#MainMenu, footer, header[data-testid="stHeader"] {{visibility: hidden; height: 0}}
.block-container {{padding-top: 1.1rem; max-width: 1240px}}
.stApp {{background: radial-gradient(1200px 500px at 85% -10%, #fff3dc 0%, #f4f6fb 45%) fixed}}
@keyframes up {{from {{opacity: 0; transform: translateY(14px)}} to {{opacity: 1; transform: none}}}}
@keyframes pop {{0% {{opacity: 0; transform: scale(.85)}} 70% {{transform: scale(1.04)}} 100% {{opacity: 1; transform: none}}}}
@keyframes shine {{0% {{background-position: 0% 50%}} 100% {{background-position: 200% 50%}}}}
@keyframes pulse {{0% {{box-shadow: 0 0 0 0 var(--pc, #ff4d4f88)}} 70% {{box-shadow: 0 0 0 10px #0000}}
                   100% {{box-shadow: 0 0 0 0 #0000}}}}
@keyframes grow {{from {{width: 0}}}}
@property --p {{syntax: '<number>'; inherits: true; initial-value: 0}}
@property --n {{syntax: '<integer>'; inherits: true; initial-value: 0}}
@keyframes fill {{from {{--p: 0}}}}
@keyframes count {{from {{--n: 0}}}}

.hero {{position: relative; overflow: hidden; color: #fff; border-radius: 24px; padding: 30px 40px 24px;
        background: linear-gradient(115deg, {INK} 0%, {INK2} 45%, #3a2f6b 75%, {INK} 100%);
        background-size: 200% 100%; animation: shine 14s linear infinite alternate; margin-bottom: 18px}}
.hero:after {{content: ""; position: absolute; right: -80px; top: -80px; width: 320px; height: 320px;
              border-radius: 50%; background: radial-gradient({SUN}55, #0000 70%)}}
.hero .logo {{color: #fff; font-size: 50px; font-weight: 800; margin: 0; letter-spacing: -1.5px; line-height: 1.1;
              animation: up .6s both}}
.hero .logo em {{color: {SUN}; font-style: normal}}
.hero .tag {{color: #c9d3e6; font-size: 20px; margin: 6px 0 0; max-width: 760px; animation: up .6s .15s both}}
.hero .crew {{display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-top: 20px}}
.hero .who {{background: #ffffff12; border: 1px solid #ffffff1f; border-radius: 16px; padding: 14px;
             animation: up .55s both; backdrop-filter: blur(4px); transition: transform .2s, background .2s}}
.hero .who:hover {{transform: translateY(-4px); background: #ffffff1c}}
.hero .who .av {{width: 44px; height: 44px; border-radius: 50%; background: var(--c); display: flex;
                 align-items: center; justify-content: center; font-size: 22px; animation: pop .5s both;
                 animation-delay: inherit}}
.hero .who b {{display: block; font-size: 17px; margin-top: 8px}}
.hero .who small {{color: #c9d3e6; font-size: 13px; line-height: 1.3; display: block}}
.hero .who .k {{margin-top: 8px}}
.hero .who .k span {{display: inline-block; font-size: 10.5px; font-weight: 700; color: {SUN};
                     background: #f5a6231f; border-radius: 99px; padding: 2px 8px; margin: 2px 3px 0 0}}
.hero .proof {{display: flex; gap: 10px; flex-wrap: wrap; margin-top: 20px; animation: up .6s 1.1s both}}
.hero .proof span {{background: #ffffff14; border-radius: 99px; padding: 5px 13px; font-size: 13px; color: #fff}}
.hero .proof span b {{color: {SUN}}}

.stepper {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 4px 0 20px}}
.step {{background: #fff; border-radius: 16px; padding: 14px 18px; border: 2px solid {LINE}; display: flex;
        gap: 14px; align-items: center; transition: all .3s; animation: up .5s both}}
.step .n {{width: 38px; height: 38px; border-radius: 50%; display: flex; align-items: center;
           justify-content: center; font-weight: 800; background: {LINE}; color: {MUTED}; flex-shrink: 0}}
.step b {{display: block; color: {INK}; font-size: 16px}} .step small {{color: {MUTED}; font-size: 13px}}
.step.active {{border-color: {SUN}; box-shadow: 0 8px 24px #f5a62333}}
.step.active .n {{background: {SUN}; color: {INK}; --pc: #f5a62388; animation: pulse 1.6s infinite}}
.step.done .n {{background: {GREEN}; color: #fff}}

.sec {{display: flex; align-items: baseline; gap: 12px; margin: 22px 0 6px; animation: up .5s both}}
.sec .n {{background: {INK}; color: {SUN}; font-weight: 800; border-radius: 10px; padding: 2px 11px}}
.sec h3 {{margin: 0 !important; padding: 0 !important; color: {INK}}}
.hint {{color: {MUTED}; font-size: 14px; margin: 0 0 10px}}
.demo {{background: linear-gradient(120deg, #fff 0%, #fff7e8 100%); border: 2px dashed {SUN}; border-radius: 18px;
        padding: 16px 20px; animation: up .5s .2s both}}
.demo b {{color: {INK}; font-size: 17px}} .demo p {{color: {MUTED}; margin: 4px 0 0; font-size: 14px}}

.vcard {{background: #fff; border-radius: 16px; padding: 16px; box-shadow: 0 2px 12px #13203b12;
         border-top: 5px solid var(--c); height: 100%; transition: transform .2s, box-shadow .2s;
         animation: up .45s both}}
.vcard:hover {{transform: translateY(-3px); box-shadow: 0 10px 26px #13203b1f}}
.vhead {{display: flex; align-items: center; gap: 12px}}
.avatar {{width: 48px; height: 48px; border-radius: 50%; background: var(--c); color: #fff; display: flex;
          align-items: center; justify-content: center; font-size: 24px; flex-shrink: 0}}
.vname {{font-weight: 700; font-size: 18px; color: {INK}}}
.vsum {{color: {MUTED}; font-size: 13px; line-height: 1.3}}
.vtest {{color: {INK}; font-size: 14px; margin-top: 10px; line-height: 1.4}}
.chips {{margin-top: 8px}}
.chip {{display: inline-block; background: #13203b0d; color: {INK}; border-radius: 99px; padding: 2px 9px;
        font-size: 11.5px; margin: 3px 4px 0 0; font-weight: 600}}
.vcard.intro {{min-height: 290px}}

.status {{margin-top: 10px; border-radius: 10px; padding: 9px 12px; font-size: 13.5px; line-height: 1.4}}
.status b {{display: block; font-size: 14.5px; margin-bottom: 2px}}
.s-wait, .s-skip, .s-stop {{background: #eef1f7; color: {MUTED}}}
.s-run, .s-unclear {{background: #fff6e5; color: #8a5a00}}
.s-ok {{background: #e7f6ec; color: {GREEN}}} .s-ko {{background: #fdecec; color: {RED}}}

.badge {{display: inline-flex; align-items: center; gap: 6px; border-radius: 99px; padding: 3px 11px;
         font-size: 12.5px; font-weight: 700}}
.badge.run {{background: #fff1d6; color: #8a5a00}}
.badge.run i {{width: 8px; height: 8px; border-radius: 50%; background: #ff4d4f; --pc: #ff4d4f88;
               animation: pulse 1.2s infinite}}
.badge.ok {{background: #e7f6ec; color: {GREEN}}} .badge.ko {{background: #fdecec; color: {RED}}}
.badge.wait, .badge.skip, .badge.stop {{background: #eef1f7; color: {MUTED}}}
.badge.unclear {{background: #fff6e5; color: #8a5a00}}

.lhead {{display: flex; align-items: center; justify-content: space-between; background: #fff;
         border-radius: 14px 14px 0 0; padding: 10px 14px; border-top: 4px solid var(--c);
         box-shadow: 0 2px 12px #13203b12}}
.lhead .who {{display: flex; align-items: center; gap: 10px; font-weight: 700; color: {INK}}}
.lhead .who .avatar {{width: 34px; height: 34px; font-size: 17px}}
.lhead .who small {{display: block; font-weight: 400; color: {MUTED}; font-size: 12px}}
.lfoot {{background: #fff; border-radius: 0 0 14px 14px; padding: 10px 14px 12px; margin-top: -6px;
         box-shadow: 0 2px 12px #13203b12; min-height: 92px}}
.lfoot .t {{color: {INK}; font-size: 13.5px; line-height: 1.4; animation: up .35s both}}
.lfoot .a {{color: {MUTED}; font-size: 12px; margin-top: 4px; font-family: ui-monospace, Menlo, monospace}}
.bar {{height: 6px; background: {LINE}; border-radius: 99px; margin-top: 9px; overflow: hidden}}
.bar div {{height: 100%; background: var(--c); border-radius: 99px; transition: width .5s}}
.screen0 {{background: repeating-linear-gradient(45deg, #eef1f7, #eef1f7 12px, #f6f8fc 12px, #f6f8fc 24px);
           height: 300px; display: flex; align-items: center; justify-content: center; color: {MUTED};
           font-size: 14px; box-shadow: 0 2px 12px #13203b12}}
.live {{background: {INK}; color: #fff; border-radius: 14px; padding: 12px 18px; margin: 4px 0 14px;
        display: flex; align-items: center; gap: 14px; animation: up .4s both}}
.live .dot {{width: 11px; height: 11px; border-radius: 50%; background: #ff4d4f; --pc: #ff4d4f88;
             animation: pulse 1.4s infinite}}
.live b {{color: {SUN}}} .live .u {{color: #c9d3e6; font-size: 13px}}

.ring {{--p: 0; --c: {SUN}; width: 150px; height: 150px; border-radius: 50%; flex-shrink: 0;
        background: conic-gradient(var(--c) calc(var(--p) * 1%), {LINE} 0); display: grid; place-items: center;
        animation: fill 1.4s cubic-bezier(.2, .8, .2, 1) both}}
.ring > div {{width: 118px; height: 118px; border-radius: 50%; background: #fff; display: grid; place-items: center;
              text-align: center}}
.ring b {{font-size: 38px; font-weight: 800; color: {INK}; line-height: 1}}
.ring small {{color: {MUTED}; font-size: 12px}}
.scorecard {{background: #fff; border-radius: 20px; padding: 22px 28px; box-shadow: 0 4px 20px #13203b14;
             display: flex; align-items: center; gap: 30px; margin: 6px 0 16px; animation: up .5s both}}
.scorecard .ttl {{font-size: 24px; font-weight: 800; color: {INK}}}
.scorecard .lbl {{color: {MUTED}; font-size: 15px; margin-top: 4px}}
.scorecard .verdict {{display: inline-block; margin-top: 10px; border-radius: 10px; padding: 6px 12px;
                      font-weight: 700; font-size: 14px}}
.metrics {{display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin: 6px 0 16px}}
.metric {{background: #fff; border-radius: 14px; padding: 14px 16px; box-shadow: 0 2px 10px #13203b12;
          animation: up .5s both}}
.metric .v {{font-size: 30px; font-weight: 800; color: {INK}; line-height: 1.1}}
.metric .v.num {{animation: count 1.2s ease-out both; counter-reset: n var(--n)}}
.metric .v.num:after {{content: counter(n)}}
.metric .l {{color: {MUTED}; font-size: 13px}}

.crit {{background: #fff; border-radius: 16px; padding: 4px 0 6px; box-shadow: 0 2px 12px #13203b12;
        margin: 10px 0 4px; overflow: hidden; animation: up .5s both}}
.crit .h {{display: flex; justify-content: space-between; align-items: center; padding: 12px 18px;
           border-bottom: 1px solid {LINE}}}
.crit .h b {{color: {INK}; font-size: 16px}}
.crit .h a {{color: {MUTED}; font-size: 12.5px; text-decoration: none}}
.bx {{padding: 10px 18px; border-bottom: 1px solid #f1f3f8}}
.bx:last-child {{border-bottom: 0}}
.bx .t {{font-weight: 700; color: {INK}}} .bx .w {{color: {MUTED}; font-size: 13px; margin: 2px 0 4px}}
.sev {{display: inline-block; border-radius: 6px; padding: 1px 8px; font-size: 11.5px; font-weight: 800;
       letter-spacing: .3px; margin-right: 6px}}
.sev.crit-c {{background: #fdecec; color: {RED}}} .sev.crit-s {{background: #fff1d6; color: #8a5a00}}
.face {{display: inline-block; width: 22px; height: 22px; border-radius: 50%; background: var(--c);
        text-align: center; font-size: 12px; line-height: 22px; margin-right: 3px}}

.side {{text-align: center; font-weight: 800; letter-spacing: 2px; font-size: 14px; padding: 6px;
        border-radius: 8px; margin-bottom: 10px}}
.delta {{background: {INK}; color: #fff; border-radius: 18px; padding: 18px 24px; display: flex; gap: 18px;
         align-items: center; margin: 4px 0 16px; animation: pop .6s both}}
.delta .big {{font-size: 44px; font-weight: 800; color: {SUN}}}
.delta small {{color: #c9d3e6}}
table.how {{width: 100%; border-collapse: collapse; background: #fff; border-radius: 14px; overflow: hidden}}
table.how td, table.how th {{padding: 10px 12px; border-bottom: 1px solid #eef1f7; text-align: left;
        vertical-align: top; font-size: 14px}}
table.how th {{background: {INK}; color: #fff}}

button[data-testid="stBaseButton-primary"] {{background: {SUN}; border: 0; color: {INK}; padding: 12px 0;
        border-radius: 12px; transition: transform .15s, box-shadow .15s}}
button[data-testid="stBaseButton-primary"] p {{font-weight: 800; font-size: 18px}}
button[data-testid="stBaseButton-primary"]:hover {{background: #ffb83d; color: {INK}; transform: translateY(-2px);
        box-shadow: 0 8px 20px #f5a62355}}
button[data-testid="stBaseButton-secondary"] {{border-radius: 99px; border-color: {LINE}}}
button[data-testid="stBaseButton-secondary"]:hover {{border-color: {SUN}; color: {INK}}}
.stTabs [data-baseweb="tab"] {{font-size: 16px; font-weight: 600}}
div[data-testid="stTextInput"] input {{border-radius: 10px}}
[data-testid="stElementToolbar"] {{display: none}}
.screen0 {{height: 315px}}
</style>
"""


def _delay(i, base=0.35, gap=0.18):
    return f"animation-delay: {base + i * gap:.2f}s"


def hero(personas):
    crew = "".join(
        f"<div class='who' style='--c:{COLORS.get(p.key, SUN)}; {_delay(i)}'><div class='av'>{escape(p.emoji)}</div>"
        f"<b>{escape(p.name)}</b><small>{escape(p.summary)}</small>"
        f"<div class='k'>{''.join(f'<span>WCAG {escape(c.split()[0])}</span>' for c in WCAG.get(p.key, []))}</div></div>"
        for i, p in enumerate(personas))
    return ("<div class='hero'><div class='logo'>Access<em>Twin</em></div>"
            "<p class='tag'>Four AI visitors with disabilities use your website in a real browser. "
            "Watch them live, see exactly where they get stuck, and get the code to fix it.</p>"
            f"<div class='crew'>{crew}</div>"
            "<div class='proof'><span><b>97 %</b> correct verdicts on 90 test cases</span>"
            "<span><b>WCAG 2.2</b> criteria, axe-core audit</span>"
            "<span>🛡️ <b>Safe mode</b>: nothing is ever submitted on real sites</span>"
            "<span>🤖 Bot walls and CAPTCHAs are never bypassed</span></div></div>")


def stepper(current):
    """current: 1 choose, 2 watch, 3 report (a step before the current one shows as done)."""
    steps = [("Choose a site and a task", "Pick an example or type your own"),
             ("Watch the visitors live", "Four visitors, side by side"),
             ("Get the report and the fixes", "WCAG criteria, code to change")]
    out = []
    for i, (title, sub) in enumerate(steps, 1):
        cls = "active" if i == current else "done" if i < current else ""
        mark = "✓" if i < current else str(i)
        out.append(f"<div class='step {cls}' style='{_delay(i - 1, 0.1, 0.1)}'><div class='n'>{mark}</div>"
                   f"<div><b>{title}</b><small>{sub}</small></div></div>")
    return f"<div class='stepper'>{''.join(out)}</div>"


def section(n, title, hint="", anchor=""):
    return (f"<div class='sec' id='{anchor}'><span class='n'>{n}</span><h3>{escape(title)}</h3></div>"
            + (f"<p class='hint'>{hint}</p>" if hint else ""))


def demo_box():
    return ("<div class='demo'><b>New here? Watch the 1-minute demo.</b>"
            "<p>BrokenBank is a small bank sign-up page with four classic accessibility mistakes. The visitors try "
            "the broken page, then the fixed one: you see each barrier appear, then disappear.</p></div>")


def visitor_card(persona, state="", detail=""):
    """state: '' (intro), wait, run, ok, ko, skip, unclear, stop"""
    c = COLORS.get(persona.key, SUN)
    title = ("✅ " if state == "ok" else "❌ " if state == "ko" else "") + TITLES.get(state, "")
    body = (f"<div class='status s-{state}'><b>{title}</b>{escape(detail)}</div>" if state
            else f"<div class='vtest'>{escape(TESTS.get(persona.key, ''))}</div>" + chips(persona.key))
    return (f"<div class='vcard{'' if state else ' intro'}' style='--c:{c}'><div class='vhead'>"
            f"<div class='avatar'>{persona.emoji}</div><div><div class='vname'>{escape(persona.name)}</div>"
            f"<div class='vsum'>{escape(persona.summary)}</div></div></div>{body}</div>")


def chips(key):
    return "<div class='chips'>" + "".join(f"<span class='chip'>WCAG {escape(c)}</span>"
                                           for c in WCAG.get(key, [])) + "</div>"


def badge(state):
    dot = "<i></i>" if state == "run" else ICONS.get(state, "")
    return f"<span class='badge {state}'>{dot} {TITLES.get(state, '')}</span>"


def live_head(persona, state):
    c = COLORS.get(persona.key, SUN)
    return (f"<div class='lhead' style='--c:{c}'><div class='who'><div class='avatar' style='--c:{c}'>"
            f"{persona.emoji}</div><div>{escape(persona.name)}<small>{escape(persona.summary)}</small></div></div>"
            f"{badge(state)}</div>")


def live_screen_placeholder(text="Opening the website…"):
    return f"<div class='screen0'>{escape(text)}</div>"


def live_foot(persona, thought, action="", step=0, max_steps=30):
    c = COLORS.get(persona.key, SUN)
    width = min(100, round(step * 100 / max_steps)) if step else 2
    count = f"Step {step} · " if step else ""
    return (f"<div class='lfoot' style='--c:{c}'><div class='t'>{count}{escape(thought)}</div>"
            + (f"<div class='a'>{escape(action[:150])}</div>" if action else "")
            + f"<div class='bar'><div style='width:{width}%'></div></div></div>")


def live_banner(text, url):
    return (f"<div class='live'><div class='dot'></div><div><b>LIVE</b> · {escape(text)}"
            f"<div class='u'>{escape(url)}</div></div></div>")


def state_of(visit):
    if visit.status == "error" and visit.reason.startswith("Stopped"):
        return "stop"
    return {"success": "ok", "refused": "skip", "stuck": "unclear"}.get(visit.status, "ko")


def score_card(ok, total, title, subtitle="visitors completed the task"):
    share = round(ok * 100 / total) if total else 0
    color = GREEN if total and ok == total else RED if ok == 0 else SUN
    verdict = ("Everyone got through." if total and ok == total else
               "Nobody got through: the barriers below block every visitor." if ok == 0 else
               f"{total - ok} of {total} visitors were blocked.")
    vcol = ("#e7f6ec", GREEN) if ok == total and total else ("#fdecec", RED) if ok == 0 else ("#fff1d6", "#8a5a00")
    return (f"<div class='scorecard'><div class='ring' style='--p:{share}; --c:{color}'><div><div><b>{ok}/{total}</b>"
            f"<br><small>{share} %</small></div></div></div><div><div class='ttl'>{escape(title)}</div>"
            f"<div class='lbl'>{escape(subtitle)}</div><div class='verdict' style='background:{vcol[0]};"
            f"color:{vcol[1]}'>{verdict}</div></div></div>")


def metrics(items):
    """items: [(value, label), ...]; whole numbers count up when they appear."""
    cells = []
    for i, (v, l) in enumerate(items):
        if isinstance(v, int):
            val = f"<div class='v num' style='--n:{v}'></div>"
        else:
            val = f"<div class='v'>{escape(str(v))}</div>"
        cells.append(f"<div class='metric' style='{_delay(i, 0.05, 0.08)}'>{val}<div class='l'>{escape(l)}</div></div>")
    return f"<div class='metrics'>{''.join(cells)}</div>"


def criterion_box(criterion, rows):
    """rows: [(issue, places, [persona, ...]), ...] for one WCAG criterion."""
    link = ""
    num = criterion.split()[0] if criterion else ""
    if num[:1].isdigit():
        link = "<a href='https://www.w3.org/WAI/WCAG22/quickref/' target='_blank'>WCAG 2.2 quick reference ↗</a>"
    items = []
    for issue, places, who in rows:
        sev = ("crit-c", f"BLOCKS {len(who)} VISITORS" if len(who) > 1 else "BLOCKER")
        faces = "".join(f"<span class='face' style='--c:{COLORS.get(p.key, SUN)}' title='{escape(p.name)}'>"
                        f"{p.emoji}</span>" for p in who)
        where = f" · {places} places on the page" if places > 1 else ""
        items.append(f"<div class='bx'><span class='sev {sev[0]}'>{sev[1]}</span><span class='t'>"
                     f"{escape(issue.title)}</span><div class='w'>Blocks {faces} "
                     f"{escape(', '.join(p.name for p in who))}{where}</div>Fix: {escape(issue.fix)}</div>")
    title = f"WCAG {criterion}" if criterion else "Other barriers"
    return f"<div class='crit'><div class='h'><b>{escape(title)}</b>{link}</div>{''.join(items)}</div>"


def delta(before, after, total):
    gain = after - before
    return (f"<div class='delta'><div class='big'>{'+' if gain >= 0 else ''}{gain}</div><div><b>"
            f"{'visitor' if abs(gain) == 1 else 'visitors'} more get through after the fix</b><br>"
            f"<small>Before: {before}/{total} · After: {after}/{total}. Same visitors, same task.</small></div></div>")


def side_label(text, color):
    return f"<div class='side' style='background:{color}1f;color:{color}'>{text}</div>"


def how_table(personas):
    rows = "".join(f"<tr><td><b>{escape(p.emoji)} {escape(p.name)}</b><br><span class='vsum'>"
                   f"{escape(p.summary)}</span></td><td>{escape(HOW.get(p.key, ''))}</td>"
                   f"<td>{'<br>'.join(escape(c) for c in WCAG.get(p.key, []))}</td></tr>" for p in personas)
    return ("<table class='how'><tr><th>Visitor</th><th>How AccessTwin simulates it</th>"
            f"<th>WCAG 2.2 criteria tested</th></tr>{rows}</table>")
