"""Helpers that read a page the way a visitor would perceive it."""

from dataclasses import dataclass

# Tags each visible element with data-at-id and returns what a sighted person could see.
# Text contrast is computed with the WCAG formula, so a visitor with low vision can be told
# which texts are too pale to read.
ELEMENTS_JS = r"""
() => {
  document.querySelectorAll('[data-at-id]').forEach(e => e.removeAttribute('data-at-id'));
  const lum = (c) => {
    const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(',').map(s => parseFloat(s));
    if (p.length === 4 && p[3] === 0) return null;
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(p[0]) + 0.7152 * f(p[1]) + 0.0722 * f(p[2]);
  };
  const bgLum = (el) => {
    for (let e = el; e; e = e.parentElement) {
      const l = lum(getComputedStyle(e).backgroundColor);
      if (l !== null) return l;
    }
    return 1;
  };
  const sel = 'h1,h2,h3,p,label,span,a,button,input,select,textarea,[onclick],[role=button],[role=alert]';
  const out = []; let id = 0;
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    const st = getComputedStyle(el);
    if (r.width <= 2 || r.height <= 2 || st.visibility === 'hidden' || st.display === 'none' || st.opacity === '0') continue;  // also skips screen-reader-only text
    const tag = el.tagName.toLowerCase();
    const isField = ['input', 'select', 'textarea'].includes(tag);
    const box = isField && ['checkbox', 'radio'].includes(el.type);
    let text = box ? '' : isField ? (el.value || el.placeholder || '') : (el.innerText || '').trim();
    if (!isField && el.querySelector(sel)) {
      // keep only the element's own text, its children are listed separately
      text = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(' ').trim();
    }
    const clickable = tag === 'a' || tag === 'button' || isField || el.hasAttribute('onclick')
                      || el.getAttribute('role') === 'button' || (tag === 'label' && el.htmlFor);
    if (!text && !clickable) continue;
    el.setAttribute('data-at-id', String(id));
    const fg = lum(st.color); const bg = bgLum(el);
    const contrast = fg === null ? 21 : (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05);
    out.push({
      id: id++, tag, type: el.type || '', text: text.replace(/\s+/g, ' ').slice(0, 90), clickable,
      checked: !!el.checked, x: r.x, y: r.y, w: r.width, h: r.height,
      font: parseFloat(st.fontSize), contrast: Math.round(contrast * 100) / 100,
      focusable: el.tabIndex >= 0 && !el.disabled,
      in_view: r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth,
    });
  }
  return out;
}
"""

FOCUSED_JS = r"""
() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  return el.getAttribute('data-at-id');
}
"""


@dataclass
class Element:
    id: int
    tag: str
    type: str
    text: str
    clickable: bool
    checked: bool
    x: float
    y: float
    w: float
    h: float
    font: float
    contrast: float
    focusable: bool
    in_view: bool = True

    @property
    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2

    def visual_kind(self):
        """What a sighted person sees: a text box, a checkbox, a button... not the HTML attributes."""
        if self.tag in ("input", "textarea"):
            if self.type in ("checkbox", "radio"):
                return self.type
            if self.type in ("submit", "button"):
                return "button"
            return "text box"
        if self.tag == "select":
            return "drop-down list"
        if self.tag == "a":
            return "link"
        if self.tag == "button" or self.clickable and self.tag not in ("label",):
            return "button"
        return "text"

    def describe(self, text=None):
        """One line, e.g. '[3] text box ""'."""
        kind = self.visual_kind()
        extra = " [checked]" if self.checked else ""
        shown = self.text if text is None else text
        if not shown and kind in ("button", "link"):
            return f"[{self.id}] {kind} (an icon, no text){extra}"
        return f'[{self.id}] {kind} "{shown}"{extra}' + (" (clickable)" if self.clickable else "")


def list_elements(page):
    return [Element(**e) for e in page.evaluate(ELEMENTS_JS)]


def scroll_state(page):
    """(more content above?, more content below?)"""
    return page.evaluate("() => [window.scrollY > 5, window.scrollY + window.innerHeight < document.documentElement.scrollHeight - 5]")


ARIA_LIMIT = 6000


def element_box(page, el_id):
    """Scroll the element into view if needed and return its fresh bounding box (or None)."""
    loc = page.locator(f'[data-at-id="{el_id}"]').first
    if loc.count() == 0:
        return None
    try:
        loc.scroll_into_view_if_needed(timeout=2000)
    except Exception:
        pass
    return loc.bounding_box()


def page_text(page):
    return page.locator("body").inner_text()


def aria_tree(page):
    """What a screen reader exposes: the accessibility tree of the page."""
    tree = ""
    for _ in range(3):  # the page may be in the middle of loading the next one: wait and try again
        try:
            tree = page.locator("body").aria_snapshot(timeout=5000)
            break
        except Exception:
            try:
                page.wait_for_load_state("load", timeout=5000)
            except Exception:
                pass
    if not tree:
        return "(the page is still loading: nothing can be read yet)"
    if len(tree) > ARIA_LIMIT:
        tree = tree[:ARIA_LIMIT] + "\n... (the page goes on; use jump_to to reach other parts)"
    return tree


def focused_description(page):
    """The accessibility node of the focused element, as a screen reader would announce it."""
    focused = page.locator(":focus")
    if focused.count() == 0:
        return "nothing is focused (you are at the top of the page)"
    try:
        snap = focused.first.aria_snapshot(timeout=5000).strip()
    except Exception:  # the focused element went away (the page changed)
        return "nothing is focused (the page has just changed)"
    try:  # a drop-down list: a screen reader says its current choice, whatever the option list looks like
        chosen = page.evaluate("""() => { const e = document.activeElement;
            return e && e.tagName === 'SELECT' && e.selectedOptions.length ? e.selectedOptions[0].text.trim() : null; }""")
    except Exception:
        chosen = None
    if chosen is not None:
        first = snap.splitlines()[0] if snap else "- combobox"
        return f'{first} current choice: "{chosen}" (Down and Up arrows change it)'
    return snap or "an element with no name and no role"
