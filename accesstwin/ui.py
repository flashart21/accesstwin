"""Look of the Streamlit app, kept in Python strings: a calm green page, white rounded surfaces, very little text.
Green is for actions and success, clay only for what blocked someone. No emoji."""

import re
from html import escape

from accesstwin import people

BG, INK, GREEN, CLAY, WHITE, BAR = "#e8f0ec", "#16302a", "#1d5c4c", "#b4513a", "#ffffff", "#eef2f0"
SOFT = "#4d6660"
FONT = '"Figtree", Arial, sans-serif'

LINE = {"sarah": "Sarah is blind", "george": "George is 78", "mike": "Mike has a tremor", "emma": "Emma is dyslexic"}
SEES = {"sarah": "What Sarah hears", "george": "What George sees", "mike": "Where Mike clicks",
        "emma": "What Emma reads"}
STOPS = {"sarah": "Her screen reader never finds the button.", "george": "The pale labels vanish.",
         "mike": "His clicks miss the tiny checkbox.", "emma": "The error is written in code."}
_ICON = {  # simple line icons, drawn here so no emoji and no image files are needed
    "sarah": "<path d='M4 15v-3a8 8 0 0 1 16 0v3'/><rect x='3' y='14' width='4.5' height='6.5' rx='1.8'/>"
             "<rect x='16.5' y='14' width='4.5' height='6.5' rx='1.8'/>",
    "george": "<path d='M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z'/><circle cx='12' cy='12' r='3'/>",
    "mike": "<path d='M6 3.5l12 7.2-5.4 1.4-2.6 5.3z'/><path d='M16 17l3 3'/>",
    "emma": "<path d='M4 6.5h16M4 11.5h16M4 16.5h9'/>",
    "standard": "<path d='M12 3l7.5 3v5.5c0 4.6-3.1 8-7.5 9.5-4.4-1.5-7.5-4.9-7.5-9.5V6z'/><path d='M8.5 12l2.5 2.5 4.5-5'/>",
    "list": "<path d='M9 6.5h11M9 12h11M9 17.5h11'/><path d='M4 6.5l1 1 2-2M4 12l1 1 2-2M4 17.5l1 1 2-2'/>",
    "engine": "<circle cx='11' cy='11' r='6.5'/><path d='M16 16l4.5 4.5'/>",
    "browser": "<rect x='3' y='4.5' width='18' height='15' rx='3'/><path d='M3 9h18'/>",
    "expand": "<path d='M14 4h6v6M10 20H4v-6M20 4l-6.5 6.5M4 20l6.5-6.5'/>",
}


def icon(name, color=GREEN, size=22):
    return (f"<svg viewBox='0 0 24 24' width='{size}' height='{size}' fill='none' stroke='{color}' stroke-width='1.8' "
            f"stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>{_ICON[name]}</svg>")


DISABILITY = {"sarah": "Blind", "george": "Low vision", "mike": "Hand tremor", "emma": "Dyslexia"}
WCAG = {
    "sarah": ["1.1.1 Non-text content", "1.3.1 Info and relationships", "2.1.1 Keyboard", "4.1.2 Name, role, value"],
    "george": ["1.4.3 Contrast (minimum)", "1.4.1 Use of color", "1.4.4 Resize text"],
    "mike": ["2.5.8 Target size (minimum)"],
    "emma": ["3.3.2 Labels or instructions", "3.3.3 Error suggestion"],
}
HOW = {
    "sarah": "Hears only what a screen reader announces. Uses only the keyboard.",
    "george": "Sees a blurred page. Text below the contrast ratio disappears.",
    "mike": "Every click lands 7.5 to 11 px off. Small targets are missed.",
    "emma": "Reads plain words. Gives up on codes and jargon.",
}
PLAIN = {  # one short sentence per known barrier; other barriers keep their own title
    "keyboard-unreachable": "The keyboard cannot reach the button.",
    "pale-text": "The labels are too pale.",
    "color-contrast": "The text is too pale.",
    "small-target": "The checkbox is too small.",
    "target-size": "The click targets are too small.",
    "cryptic-error": "The error message is not clear.",
    "captcha-no-alternative": "The CAPTCHA has no audio version.",
    "button-name": "A button has no name.",
    "label": "A field has no name.",
    "link-name": "A link has no name.",
    "image-alt": "An image has no description.",
}
STATUS = {"wait": ("Waiting", SOFT), "run": ("Visiting", GREEN), "ok": ("Made it", GREEN), "ko": ("Blocked", CLAY),
          "skip": ("Not counted", SOFT), "unclear": ("Stuck", CLAY), "stop": ("Stopped", SOFT)}

CSS = f"""
<style>
@font-face {{font-family: "Figtree"; src: url("app/static/fonts/figtree.woff2") format("woff2");
             font-weight: 300 900; font-display: swap}}
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stElementToolbar"] {{display: none !important}}
.stApp {{background: {BG}}}
.block-container {{padding: 0 48px 56px !important; max-width: 1440px !important}}
.stApp, .stApp p, .stApp label, .stApp input, .stApp li, .stApp summary, .stApp button p, .stMarkdown div,
.stApp h1, .stApp h2, .stApp h3 {{font-family: {FONT}; color: {INK}}}
.stApp p, .stApp li {{font-size: 18px}}
div[data-testid="stVerticalBlock"] {{gap: 22px}}

/* header */
.st-key-top {{height: 76px; align-items: center}}
.st-key-top button p {{font-size: 17px; color: {INK} !important; text-decoration: none !important}}
.st-key-top .st-key-brand button p {{font-size: 22px; font-weight: 700; letter-spacing: -.02em}}
.st-key-top button:hover p {{color: {GREEN} !important}}

/* type */
.title {{font-size: 58px; font-weight: 700; line-height: 1.05; letter-spacing: -.035em; color: {INK};
         text-align: center; margin: 34px auto 8px; max-width: 1000px}}
.title.left {{text-align: left; margin: 26px 0 0; font-size: 50px}}
.sub {{font-size: 18px; color: {SOFT}; margin-top: 6px}}

/* buttons */
button[data-testid="stBaseButton-primary"] {{background: {GREEN}; border: 0; border-radius: 999px; height: 60px;
    padding: 0 34px}}
button[data-testid="stBaseButton-primary"] p {{color: #fff; font-weight: 600; font-size: 18px}}
button[data-testid="stBaseButton-primary"]:hover {{background: #164a3d}}
button[data-testid="stBaseButton-secondary"], .stDownloadButton button {{background: {WHITE}; border: 0;
    border-radius: 999px; height: 52px; padding: 0 28px}}
button[data-testid="stBaseButton-secondary"] p, .stDownloadButton button p {{color: {INK}; font-weight: 600;
    font-size: 17px}}
button[data-testid="stBaseButton-secondary"]:hover, .stDownloadButton button:hover {{background: #f6faf8}}
button[data-testid="stBaseButton-tertiary"] {{padding: 0; min-height: 0; border: 0}}
button[data-testid="stBaseButton-tertiary"] p {{color: {GREEN}; font-weight: 600; font-size: 18px}}
button[data-testid="stBaseButton-tertiary"]:hover p {{text-decoration: underline}}

/* search bar */
.st-key-search {{background: {WHITE}; border-radius: 999px; height: 82px; margin: -63px 0 0;
                 padding: 0 9px 0 30px; align-items: center; box-shadow: 0 14px 40px -18px rgba(22,48,42,.28);
                 flex-wrap: nowrap}}
.st-key-search div[data-testid="stTextInput"] {{flex: 1 1 0}}
.st-key-search [data-testid="stTextInputRootElement"], .st-key-search div[data-baseweb="input"],
.st-key-search div[data-baseweb="base-input"] {{border: 0 !important; border-color: transparent !important;
    background: transparent !important; box-shadow: none !important; outline: none !important}}
.st-key-search input {{font-size: 18px; background: transparent; padding-left: 0; color: {INK}}}
.st-key-search input::placeholder {{color: #7d918b}}
.st-key-search .st-key-task {{border-left: 1px solid #d6e0dc; padding-left: 22px}}
.st-key-search .stButton {{flex: 0 0 auto}}
.st-key-demo {{justify-content: center}}
details {{border: 0 !important; background: transparent}}
details summary p {{font-size: 16px !important; color: {SOFT} !important}}

/* hero */
.hero {{width: 100vw; margin-left: calc(50% - 50vw); background: {INK}; height: 446px; margin-top: -104px;
        position: relative; overflow: hidden}}
.hero .in {{max-width: 1440px; margin: 0 auto; padding: 0 48px; height: 100%; position: relative;
            box-sizing: border-box}}
.hero h1 {{font-family: {FONT}; color: #fff !important; font-size: clamp(46px, 4.1vw, 62px); font-weight: 700;
           line-height: 1.04; letter-spacing: -.035em; margin: 0; padding: 146px 0 0; max-width: 54%}}
.hero p {{color: #cfe0d9 !important; font-size: 22px; margin: 18px 0 0}}
.hero .scene {{position: absolute; right: 62px; bottom: -4px; width: min(580px, 40%); height: auto}}
.who {{animation: rise .7s cubic-bezier(.2,.7,.2,1) both}}
.who-0 {{animation-delay: .05s}} .who-1 {{animation-delay: .17s}} .who-2 {{animation-delay: .29s}}
.who-3 {{animation-delay: .41s}}
@keyframes rise {{from {{opacity: 0; transform: translateY(26px)}} to {{opacity: 1}}}}
.st-key-top {{position: relative; z-index: 5}}
.home-top .st-key-top button p {{color: #fff !important}}
.home-top .st-key-top button:hover p {{color: #cfe0d9 !important}}
.st-key-search {{position: relative; z-index: 4}}

/* the five cards */
.st-key-sec {{align-items: center; margin-top: 30px}}
.sec {{font-size: 36px; font-weight: 700; letter-spacing: -.025em; color: {INK}}}
.cards {{display: grid; grid-template-columns: repeat(5, 1fr); gap: 22px}}
.cards > div {{animation: rise .6s cubic-bezier(.2,.7,.2,1) both}}
.panel {{height: 274px; border-radius: 26px; background: {WHITE}; overflow: hidden; position: relative;
         box-sizing: border-box}}
.cap {{font-size: 19px; font-weight: 600; margin: 14px 4px 0; color: {INK}; line-height: 1.3}}
.pf {{padding: 20px 22px}}
.pf .t {{font-size: 18px; font-weight: 700; color: {INK}; margin-bottom: 8px}}
.pf .lb {{font-size: 15px; color: {SOFT}; margin: 6px 0 3px}}
.pf .in {{height: 28px; border-radius: 9px; background: {BAR}; font-size: 15px; color: {INK}; padding: 4px 10px;
          box-sizing: border-box; white-space: nowrap; overflow: hidden}}
.pf .ck {{display: flex; align-items: center; gap: 8px; font-size: 15px; margin-top: 10px; color: {INK}}}
.pf .ck i {{width: 18px; height: 18px; border-radius: 5px; background: {GREEN}; display: inline-flex;
            align-items: center; justify-content: center}}
.pf .go {{margin-top: 10px; background: {GREEN}; color: #fff; border-radius: 999px; font-size: 15px;
          font-weight: 600; text-align: center; padding: 7px 0}}
.pale .lb, .pale .ck {{color: #cfd8d4}} .pale .ck i {{background: #cfd8d4}} .pale .go {{background: #9fb8b0}}
.blurred {{filter: blur(2.6px); animation: blur 1.6s .8s both}}
.sr {{background: {INK}; padding: 24px 22px; font-size: 17px; line-height: 1.8; color: rgba(255,255,255,.68)}}
.sr div {{animation: show .4s both; color: rgba(255,255,255,.68) !important}}
.sr .end {{color: #fff !important; font-size: 19px; font-weight: 600; margin-top: 6px; line-height: 1.3}}
.emma .err {{color: {CLAY}; font-size: 18px; font-weight: 600; line-height: 1.25; margin: 4px 0 12px;
             animation: show .5s 1.3s both; word-break: break-word}}
.mike g {{animation: show .3s both}}
@keyframes show {{from {{opacity: 0}} to {{opacity: 1}}}}
@keyframes blur {{from {{filter: blur(0)}} to {{filter: blur(2.6px)}}}}

/* proof band */
.band {{background: {WHITE}; border-radius: 26px; padding: 34px 40px; display: grid;
        grid-template-columns: repeat(3, 1fr); gap: 36px; margin-top: 30px}}
.band b {{font-size: 34px; font-weight: 700; letter-spacing: -.02em; display: block; color: {INK}}}
.band span {{font-size: 18px; color: {SOFT}; line-height: 1.4; display: block; margin-top: 6px}}

/* live */
.st-key-stagecols > div {{align-items: flex-start}}
.stage {{background: {WHITE}; border-radius: 26px; padding: 18px; animation: show .3s both}}
.stage .body {{display: flex; gap: 16px; height: max(470px, calc(100vh - 330px)); max-height: 760px}}
.stage img {{flex: 1 1 auto; min-width: 0; width: 100%; height: 100%; object-fit: contain; object-position: center top;
             border-radius: 14px; background: {BAR}}}
.stage .lines {{flex: 0 0 300px; background: {INK}; border-radius: 14px; padding: 20px 22px; overflow: hidden;
                display: flex; flex-direction: column}}
.stage .lines .say {{flex: 1; min-height: 0; overflow: hidden; display: flex; flex-direction: column;
                     justify-content: flex-end}}
.stage .lines div {{color: rgba(255,255,255,.66) !important; font-size: 17px; line-height: 1.45; margin-top: 10px}}
.stage .lines .now {{color: #fff !important; font-weight: 600}}
.stage .lines .lab {{color: #9fc1b5 !important; font-size: 15px; font-weight: 600; margin: 0 0 6px; flex: none}}
.stage .wait {{flex: 1; display: flex; align-items: center; justify-content: center; color: {SOFT}; font-size: 18px;
               background: {BAR}; border-radius: 14px}}
.stage .foot {{display: flex; justify-content: space-between; align-items: baseline; gap: 20px; padding: 12px 6px 0}}
.stage .foot b {{font-size: 22px}} .stage .foot .word {{font-size: 21px; font-weight: 600; white-space: nowrap}}
.stage .thought {{font-size: 19px; color: {SOFT}; padding: 2px 6px 4px; min-height: 28px; line-height: 1.4}}
.pick {{display: flex; gap: 14px; align-items: center; background: {WHITE}; border-radius: 20px; padding: 10px;
        box-shadow: 0 0 0 3px transparent; transition: box-shadow .2s}}
.pick.on {{box-shadow: 0 0 0 3px {GREEN}}}
.pick .th {{flex: none; width: 104px; height: 83px; border-radius: 10px; background: {BAR}; overflow: hidden}}
.pick .th img {{width: 100%; height: 100%; object-fit: cover; object-position: top center; display: block}}
.pick .th.dark {{background: {INK}}}
.pick b {{font-size: 19px; display: block}} .pick span {{font-size: 16px; font-weight: 600}}
[class*="st-key-pick-"] {{gap: 0 !important}}
.pick {{height: 103px; box-sizing: border-box}}
[class*="st-key-pick-"] > div:has(.stButton) {{margin-top: -87px; height: 103px; position: relative; z-index: 3}}
[class*="st-key-pick-"] .stButton, [class*="st-key-pick-"] .stButton button {{width: 100% !important;
    height: 103px !important}}
[class*="st-key-pick-"] .stButton button {{opacity: 0; cursor: pointer}}
.st-key-side {{gap: 14px !important}}
.phase {{font-size: 17px; color: {SOFT}; margin-top: 4px}}
.title.live-t {{font-size: 40px; margin-top: 6px}}

/* report */
.duo {{display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 8px}}
.duo > div {{border-radius: 26px; padding: 34px 38px}}
.duo .v {{font-size: 76px; font-weight: 700; letter-spacing: -.04em; line-height: 1}}
.duo .l {{font-size: 21px; font-weight: 600; margin-top: 8px}}
.st-key-rows {{background: {WHITE}; border-radius: 26px; padding: 14px 34px 18px; gap: 6px !important}}
.st-key-rows div[data-testid="stHorizontalBlock"] {{align-items: center; min-height: 64px}}
.st-key-rows hr {{margin: 0; border-color: #e3ebe7}}
.vname {{font-size: 21px; font-weight: 700}}
.who-row {{display: flex; align-items: center; gap: 14px}}
.note {{font-size: 20px; color: {INK}; margin-top: -6px}}
.plain {{font-size: 18px; color: {INK}}}
.fix {{background: {BG}; border-radius: 18px; padding: 18px 22px; font-size: 16px; line-height: 1.5}}
.fix code {{display: block; background: {WHITE}; color: {INK}; border-radius: 12px; padding: 10px 14px;
            margin-top: 10px; font-size: 15px; white-space: pre-wrap; font-family: ui-monospace, Menlo, monospace}}

/* how it works */
.four {{display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px; margin-top: 10px}}
.four > div {{background: {WHITE}; border-radius: 26px; padding: 28px 28px}}
.four b {{font-size: 21px}} .four p {{font-size: 18px; margin: 10px 0 12px; line-height: 1.45}}
.four small {{font-size: 15px; color: {SOFT}; line-height: 1.6; display: block}}
.calm {{font-size: 20px; line-height: 1.55; max-width: 900px; margin-top: 10px}}

@media (max-width: 700px) {{
  .hero {{height: auto; padding: 24px 0 96px}}
  .hero .in {{padding: 0 20px}}
  .hero h1 {{font-size: 36px}}
  .hero p {{font-size: 18px}}
  .hero .scene {{display: none}}
  .st-key-search {{flex-direction: column !important; height: auto; border-radius: 24px; padding: 10px 14px 14px;
    margin-top: -72px; align-items: stretch !important}}
  .st-key-search > *, .st-key-search div[data-testid="stTextInput"] {{flex: 0 0 auto !important; width: 100% !important}}
  .st-key-search .st-key-task {{border-left: 0; border-top: 1px solid #d6e0dc; padding-left: 0}}
  .st-key-search .stButton button {{width: 100%}}
}}
@media (prefers-reduced-motion: reduce) {{
  *, *:before, *:after {{animation: none !important; transition: none !important}}
}}
</style>
"""


def title(text, left=False, extra=""):
    return f"<div class='title{' left' if left else ''} {extra}'>{escape(text)}</div>"


def sub(text):
    return f"<div class='sub'>{escape(text)}</div>"


def hero():
    return ("<div class='hero'><div class='in'><h1>One in six people<br>lives with a disability.</h1>"
            "<p>Watch four simulated visitors try your website.</p>" + people.scene() + "</div></div>")


def _form(rows):
    return "".join(f"<div class='lb'>{lb}</div><div class='in'>{escape(val)}</div>" for lb, val in rows)


TICK = ("<i><svg viewBox='0 0 24 24' width='13' height='13' fill='none' stroke='#fff' stroke-width='3.2' "
        "stroke-linecap='round' stroke-linejoin='round'><path d='M5 12.5l4.5 4.5L19 7.5'/></svg></i>")


def cards():
    """The same sign-up page, first as most people see it, then as each visitor perceives it."""
    form = (f"<div class='t'>Open an account</div>{_form([('Full name', 'Alex Roy'), ('Email', 'alex@mail.com')])}"
            f"<div class='ck'>{TICK}I accept</div><div class='go'>Create account</div>")
    normal = f"<div class='panel'><div class='pf'>{form}</div></div>"
    items = ["Full name", "Email", "I accept, checkbox"]
    sarah = "".join(f"<div style='animation-delay:{.4 + i * .45:.2f}s'>{t}</div>" for i, t in enumerate(items))
    sarah = (f"<div class='panel sr'>{sarah}"
             f"<div class='end' style='animation-delay:1.9s'>End of page. No button.</div></div>")
    george = f"<div class='panel'><div class='pf pale blurred'>{form}</div></div>"
    dots = "".join(f"<g style='animation-delay:{.6 + i * .5:.1f}s'><circle cx='{x}' cy='{y}' r='20' fill='{CLAY}' "
                   f"opacity='.16'/><circle cx='{x}' cy='{y}' r='7' fill='{CLAY}'/></g>"
                   for i, (x, y) in enumerate(((40, 78), (124, 170), (46, 186))))
    mike = (f"<div class='panel'><svg class='mike' viewBox='0 0 230 250' width='100%' height='100%' role='img' "
            f"aria-label='Three clicks miss a small checkbox'>"
            f"<rect x='58' y='104' width='44' height='44' rx='10' fill='#fff' stroke='{INK}' stroke-width='3'/>"
            f"<text x='116' y='133' font-size='18' fill='{INK}' font-family='Figtree, Arial'>I accept</text>"
            f"{dots}</svg></div>")
    emma = (f"<div class='panel'><div class='pf emma'><div class='t'>Open an account</div>"
            f"<div class='err'>Error 0x3F: validation_failed (fmt=ISO8601)</div>"
            f"{_form([('Date of birth', '25/09/1994')])}</div></div>")
    caps = ["You sign up in a minute.", "Sarah never hears the button.", "George cannot read the labels.",
            "Mike cannot hit the box.", "Emma cannot understand the error."]
    cells = "".join(f"<div style='animation-delay:{.1 + i * .08:.2f}s'>{body}<div class='cap'>{cap}</div></div>"
                    for i, (body, cap) in enumerate(zip([normal, sarah, george, mike, emma], caps)))
    return f"<div class='cards'>{cells}</div>"


def band():
    items = [("WCAG 2.2", "Every barrier is matched to the international accessibility standard."),
             ("87 of 90", "verdicts correct on pages with a known answer."),
             ("Nothing sent", "Forms on real websites are always stopped.")]
    return "<div class='band'>" + "".join(f"<div><b>{t}</b><span>{d}</span></div>" for t, d in items) + "</div>"


def short(text, limit=60):
    """One short thought for display: the first sentence, cut at a word. The stored log is not changed."""
    text = re.split(r"(?<=[.!?;:])\s", (text or "").strip(), maxsplit=1)[0].rstrip(".;:")
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _img(b64):
    return f"<img alt='' src='data:image/jpeg;base64,{b64}'>" if b64 else "<div class='wait'>Opening the website</div>"


def stage(name, b64, thought, state, lines=None):
    """The selected visitor's whole browser window; for Sarah, the screen reader's words beside it."""
    word, color = STATUS.get(state, ("", SOFT))
    side = ""
    if lines is not None:
        shown = lines[-9:]
        side = ("<div class='lines'><div class='lab'>What the screen reader says</div><div class='say'>" + "".join(
            f"<div class='{'now' if i == len(shown) - 1 else ''}'>{escape(t)}</div>" for i, t in enumerate(shown))
            + "</div></div>")
    return (f"<div class='stage'><div class='body'>{_img(b64)}{side}</div>"
            f"<div class='foot'><b>{escape(name)}</b><span class='word' style='color:{color}'>{word}</span></div>"
            f"<div class='thought'>{escape(short(thought, 110))}</div></div>")


def pick(key, name, thumb, state, on):
    word, color = STATUS.get(state, ("", SOFT))
    th = f"<img alt='' src='data:image/jpeg;base64,{thumb}'>" if thumb else ""
    return (f"<div class='pick{' on' if on else ''}'><div class='th'>{th}</div>"
            f"<div><b>{escape(name)}</b><span style='color:{color}'>{word}</span></div></div>")


def state_of(visit):
    if visit.status == "error" and visit.reason.startswith("Stopped"):
        return "stop"
    return {"success": "ok", "refused": "skip", "stuck": "unclear"}.get(visit.status, "ko")


def duo(before, after, total):
    def cell(ok, word):
        good = total and ok == total
        bg, fg = (GREEN, WHITE) if good else (WHITE, CLAY)
        return (f"<div style='background:{bg}'><div class='v' style='color:{fg}'>{ok} of {total}</div>"
                f"<div class='l' style='color:{fg if good else INK}'>{word}</div></div>")
    return f"<div class='duo'>{cell(before, 'before')}{cell(after, 'after')}</div>"


def one(ok, total, word):
    good = total and ok == total
    bg, fg = (GREEN, WHITE) if good else (WHITE, CLAY)
    return (f"<div class='duo' style='grid-template-columns:1fr'><div style='background:{bg}'><div class='v' "
            f"style='color:{fg}'>{ok} of {total}</div><div class='l' style='color:{fg if good else INK}'>{word}</div>"
            f"</div></div>")


def plain(issue):
    return PLAIN.get(issue.rule, issue.title)


def fix_box(issue, count):
    where = f" Found in {count} places." if count > 1 else ""
    return (f"<div class='fix'><b>WCAG {escape(issue.wcag)}.</b>{where}<br>{escape(issue.fix)}"
            + (f"<code>{escape(issue.snippet)}</code>" if issue.snippet else "") + "</div>")


def how(personas):
    cells = "".join(f"<div>{people.head(p.key, 64)}<b style='display:block;margin-top:12px'>{escape(p.name)}</b><p>{escape(HOW.get(p.key, ''))}</p>"
                    f"<small>{'<br>'.join('WCAG ' + escape(c) for c in WCAG.get(p.key, []))}</small></div>"
                    for p in personas)
    return f"<div class='four'>{cells}</div>"
