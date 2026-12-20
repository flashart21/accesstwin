"""Finds the cause of a blockage: axe-core (the standard accessibility engine) plus AccessTwin's own checks."""

import re
from dataclasses import dataclass

from . import page_tools


@dataclass
class Issue:
    rule: str
    title: str
    fix: str
    snippet: str = ""
    source: str = "AccessTwin"
    wcag: str = ""


# Which problems block which visitor.
RELEVANT = {
    "fatima": {"keyboard-unreachable", "button-name", "label", "link-name", "aria-hidden-focus", "cryptic-error",
               "captcha-no-alternative", "image-alt", "input-image-alt", "role-img-alt", "svg-img-alt",
               "aria-input-field-name", "aria-command-name", "aria-toggle-field-name", "select-name",
               "frame-title", "nested-interactive", "scrollable-region-focusable", "focus-order-semantics",
               "aria-required-children", "aria-required-parent", "aria-valid-attr-value", "duplicate-id-aria"},
    "jean": {"color-contrast", "pale-text", "cryptic-error", "link-in-text-block", "meta-viewport",
             "captcha-no-alternative"},
    "karim": {"target-size", "small-target"},
    "lina": {"cryptic-error", "label", "captcha-no-alternative"},
}

FIXES = {
    "keyboard-unreachable": ("This control works with a mouse only: it cannot be reached with Tab.",
                             "Use a real <button type=\"submit\"> instead of a clickable <div>.", "2.1.1 Keyboard"),
    "button-name": ("A button has no name: a screen reader only says \"button\".",
                    "Put visible text in the button, or add aria-label=\"Create my account\".", "4.1.2 Name, Role, Value"),
    "pale-text": ("Text is too pale to read for people with low vision.",
                  "Use a darker text color: contrast must be at least 4.5:1 (for example #1f2937 on white).",
                  "1.4.3 Contrast (Minimum)"),
    "small-target": ("A control is smaller than 24 x 24 pixels: hard to hit with a shaky hand.",
                     "Make it at least 24 x 24 px and let the label text toggle it (<label for=...>).",
                     "2.5.8 Target Size (Minimum)"),
    "captcha-no-alternative": ("A CAPTCHA image has no audio or other alternative: people who cannot see it "
                               "cannot finish.",
                               "Offer an audio CAPTCHA or a non-visual check (e.g. an invisible bot check, or "
                               "an email confirmation).", "1.1.1 Non-text Content"),
    "cryptic-error": ("An error message is technical: it does not say what to change.",
                      "Write the error in plain words and show an example, e.g. \"Write your date like 12/03/1990\".",
                      "3.3.3 Error Suggestion"),
}

def hard_to_read(text):
    """Simple readability check (no download needed): long sentences or many long words."""
    words = re.findall(r"[A-Za-zÀ-ÿ]+", text)
    if len(words) < 6:
        return False
    sentences = max(1, len(re.findall(r"[.!?]+", text)))
    long_words = sum(len(w) >= 9 for w in words) / len(words)
    return len(words) / sentences > 25 or long_words > 0.3


CRYPTIC = re.compile(r"0x[0-9a-f]+|ERR_|_failed|\w+\(\w+=", re.IGNORECASE)


CAPTCHA_JS = """() => {
  const imgs = [...document.querySelectorAll('img, canvas, iframe')].filter(e => {
    const t = ((e.alt || '') + ' ' + (e.src || '') + ' ' + (e.id || '') + ' ' + (e.className || '') + ' ' +
               (e.title || '')).toLowerCase();
    const r = e.getBoundingClientRect();
    return t.includes('captcha') && r.width > 2 && r.height > 2 && !t.includes('recaptcha');
  });
  if (!imgs.length) return '';
  const body = document.body.innerText.toLowerCase();
  const audio = document.querySelector('audio, [aria-label*="audio" i], [title*="audio" i], a[href*="audio" i]');
  if (audio || body.includes('audio')) return '';
  return imgs[0].outerHTML.slice(0, 160);
}"""


def own_checks(page):
    issues = []
    try:
        captcha = page.evaluate(CAPTCHA_JS)
    except Exception:
        captcha = ""
    if captcha:
        issues.append(_issue("captcha-no-alternative", captcha))
    for el in page_tools.list_elements(page):
        sel = f'[data-at-id="{el.id}"]'
        snippet = page.locator(sel).first.evaluate("e => e.outerHTML.slice(0, 160)")
        interactive = el.clickable and el.tag not in ("label",)
        if interactive and not el.focusable:
            issues.append(_issue("keyboard-unreachable", snippet))
        inline_link = el.tag == "a" and bool(el.text)  # links inside text are exempt in WCAG 2.5.8
        if interactive and not inline_link and ((el.w < 24 and el.h < 24) or min(el.w, el.h) < 12):
            issues.append(_issue("small-target", snippet))
        if el.text and el.tag not in ("input", "select", "textarea"):
            if el.contrast < (3 if el.font >= 18.5 else 4.5):
                issues.append(_issue("pale-text", snippet))
            hard = hard_to_read(el.text)
            if CRYPTIC.search(el.text) or ("error" in el.text.lower() and hard):
                issues.append(_issue("cryptic-error", snippet))
    return issues


def clean(html):
    """Remove the markers AccessTwin adds to the page, so the snippet shows the site's own code."""
    html = re.sub(r'\s*data-at-id="\d+"', "", html)
    return re.sub(r'\s*style=""', "", html)


def _issue(rule, snippet):
    title, fix, wcag = FIXES[rule]
    return Issue(rule, title, fix, clean(snippet), "AccessTwin", wcag)


def axe_checks(page):
    try:
        from axe_playwright_python.sync_playwright import Axe
    except ImportError:
        return []
    try:
        result = Axe().run(page, options={"resultTypes": ["violations"],
                                          "runOnly": ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"]})
    except Exception:
        return []
    issues = []
    for v in result.response.get("violations", []):
        for node in v.get("nodes", [])[:3]:
            issues.append(Issue(v["id"], v["help"], node.get("failureSummary", "").replace("\n", " "),
                                clean(node.get("html", ""))[:160], "axe-core", ", ".join(t for t in v.get("tags", []) if t.startswith("wcag"))))
    return issues


def audit_page(page, persona_key=None):
    """All issues on the page; when a visitor is given, the ones that concern that visitor come first."""
    issues = own_checks(page) + axe_checks(page)
    if persona_key:
        rel = RELEVANT.get(persona_key, set())
        issues.sort(key=lambda i: i.rule not in rel)
    return issues
