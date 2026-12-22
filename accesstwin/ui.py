"""Look of the Streamlit app, kept in Python strings: a calm green page, white rounded surfaces, very little text.
Green is for actions and success, clay only for what blocked someone. No emoji."""

import re
from html import escape

BG, INK, GREEN, CLAY, WHITE, BAR = "#e8f0ec", "#16302a", "#1d5c4c", "#b4513a", "#ffffff", "#eef2f0"
SOFT = "#4d6660"
FONT = '"Figtree", Arial, sans-serif'

LINE = {"sarah": "Sarah is blind", "george": "George is 78", "mike": "Mike has a tremor", "emma": "Emma is dyslexic"}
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
.st-key-search {{background: {WHITE}; border-radius: 999px; height: 78px; max-width: 960px; margin: 10px auto 0;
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

/* the four panels */
.strip {{display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px; margin-top: 18px}}
.panel {{height: 268px; border-radius: 26px; background: {WHITE}; overflow: hidden; position: relative}}
.name {{font-size: 21px; font-weight: 600; margin: 14px 4px 0; color: {INK}}}
.sr {{background: {INK}; padding: 30px 28px; font-size: 17px; line-height: 2; color: rgba(255,255,255,.68)}}
.sr div {{animation: show .4s both; color: rgba(255,255,255,.68) !important}}
.sr .end {{color: #fff !important; font-size: 20px; font-weight: 600; margin-top: 4px}}
.pf {{padding: 30px 28px}}
.pf .t {{font-size: 20px; font-weight: 700; color: {INK}; margin-bottom: 14px}}
.pf .lb {{font-size: 15px; color: #cfd8d4; margin: 8px 0 4px}}
.pf .in {{height: 30px; border-radius: 10px; background: {BAR}; font-size: 16px; color: {INK}; padding: 4px 12px;
          box-sizing: border-box}}
.blurred {{filter: blur(3.4px); animation: blur 1.6s .6s both}}
.emma .lb {{color: {SOFT}}}
.emma .err {{color: {CLAY}; font-size: 21px; font-weight: 600; line-height: 1.25; margin: 2px 0 12px;
             animation: show .5s 1.3s both}}
.mike g {{animation: show .3s both}}
@keyframes show {{from {{opacity: 0}} to {{opacity: 1}}}}
@keyframes blur {{from {{filter: blur(0)}} to {{filter: blur(3.4px)}}}}

/* live */
.live {{height: 400px}}
.live img {{width: 100%; height: 100%; object-fit: cover; object-position: top center; display: block;
            animation: show .35s both}}
.live.sr {{padding: 26px 26px; overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end}}
.live.sr div {{font-size: 17px; line-height: 1.6; margin-top: 8px}}
.live.sr .now {{color: #fff !important; font-weight: 600}}
.live .wait {{height: 100%; display: flex; align-items: center; justify-content: center; color: {SOFT};
              font-size: 17px}}
.row {{display: flex; justify-content: space-between; align-items: baseline; margin: 14px 4px 0}}
.row b {{font-size: 21px; font-weight: 600}}
.word {{font-size: 21px; font-weight: 600}}
.thought {{font-size: 18px; color: {SOFT}; margin: 4px 4px 0; min-height: 52px; line-height: 1.4;
           animation: show .35s both}}

/* report */
.duo {{display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 8px}}
.duo > div {{border-radius: 26px; padding: 34px 38px}}
.duo .v {{font-size: 76px; font-weight: 700; letter-spacing: -.04em; line-height: 1}}
.duo .l {{font-size: 21px; font-weight: 600; margin-top: 8px}}
.st-key-rows {{background: {WHITE}; border-radius: 26px; padding: 14px 34px 18px; gap: 6px !important}}
.st-key-rows div[data-testid="stHorizontalBlock"] {{align-items: center; min-height: 64px}}
.st-key-rows hr {{margin: 0; border-color: #e3ebe7}}
.vname {{font-size: 21px; font-weight: 700}}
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

@media (prefers-reduced-motion: reduce) {{
  *, *:before, *:after {{animation: none !important; transition: none !important}}
}}
</style>
"""


def title(text, left=False):
    return f"<div class='title{' left' if left else ''}'>{escape(text)}</div>"


def sub(text):
    return f"<div class='sub'>{escape(text)}</div>"


def _form(rows):
    return "".join(f"<div class='lb'>{lb}</div><div class='in'>{escape(val)}</div>" for lb, val in rows)


def home_strip():
    """The same sign-up page as each visitor perceives it."""
    items = ["Full name", "Email", "Date of birth", "Accept the terms"]
    sarah = "".join(f"<div style='animation-delay:{.3 + i * .45:.2f}s'>{t}</div>" for i, t in enumerate(items))
    sarah += "<div class='end' style='animation-delay:2.1s'>End of page. No button.</div>"
    george = (f"<div class='pf blurred'><div class='t'>Open your account</div>"
              f"{_form([('Full name', ''), ('Email', ''), ('Date of birth', '')])}</div>")
    dots = "".join(f"<g style='animation-delay:{.5 + i * .5:.1f}s'><circle cx='{x}' cy='{y}' r='22' fill='{CLAY}' "
                   f"opacity='.16'/><circle cx='{x}' cy='{y}' r='8' fill='{CLAY}'/></g>"
                   for i, (x, y) in enumerate(((32, 82), (128, 178), (40, 192))))
    mike = (f"<svg class='mike' viewBox='0 0 281 268' width='100%' height='100%' role='img' "
            f"aria-label='Three clicks miss a small checkbox'>"
            f"<rect x='46' y='106' width='56' height='56' rx='12' fill='#fff' stroke='{INK}' stroke-width='3'/>"
            f"<text x='120' y='141' font-size='19' fill='{INK}' font-family='Figtree, Arial'>I accept</text>"
            f"{dots}</svg>")
    emma = (f"<div class='pf emma'><div class='t'>Open your account</div>"
            f"<div class='err'>Error 0x3F: validation_failed (fmt=ISO8601)</div>"
            f"{_form([('Date of birth', '25/09/1994')])}</div>")
    panels = [("sarah", f"<div class='panel sr'>{sarah}</div>"), ("george", f"<div class='panel'>{george}</div>"),
              ("mike", f"<div class='panel'>{mike}</div>"), ("emma", f"<div class='panel'>{emma}</div>")]
    cells = "".join(f"<div>{p}<div class='name'>{LINE[k]}</div></div>" for k, p in panels)
    return f"<div class='strip'>{cells}</div>"


def short(text, limit=60):
    """One short thought for display: the first sentence, cut at a word. The stored log is not changed."""
    text = re.split(r"(?<=[.!?;:])\s", (text or "").strip(), maxsplit=1)[0].rstrip(".;:")
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def live_panel_image(src_b64):
    return f"<div class='panel live'><img alt='' src='data:image/jpeg;base64,{src_b64}'></div>"


def live_panel_reader(lines):
    """Sarah's panel: what the screen reader announced, the latest line in full white."""
    shown = lines[-7:]
    rows = "".join(f"<div class='{'now' if i == len(shown) - 1 else ''}'>{escape(t)}</div>"
                   for i, t in enumerate(shown))
    return f"<div class='panel live sr'>{rows or '<div>Opening the website</div>'}</div>"


def live_panel_wait():
    return "<div class='panel live'><div class='wait'>Opening the website</div></div>"


def live_caption(persona, state, thought):
    word, color = STATUS.get(state, ("", SOFT))
    return (f"<div class='row'><b>{escape(persona.name)}</b><span class='word' style='color:{color}'>{word}</span></div>"
            f"<div class='thought'>{escape(short(thought))}</div>")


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
    cells = "".join(f"<div><b>{escape(p.name)}</b><p>{escape(HOW.get(p.key, ''))}</p>"
                    f"<small>{'<br>'.join('WCAG ' + escape(c) for c in WCAG.get(p.key, []))}</small></div>"
                    for p in personas)
    return f"<div class='four'>{cells}</div>"
