"""The four virtual visitors. Each one perceives the page and acts on it with different limits."""

import math
import random
from dataclasses import dataclass, field

from . import page_tools

KEYBOARD_ACTIONS = ["press_tab", "press_shift_tab", "press_enter", "press_space", "press_down", "press_up",
                    "type_text", "jump_to", "done", "give_up"]
POINTER_ACTIONS = ["click", "type_text", "press_enter", "scroll_down", "scroll_up", "done", "give_up"]
ROTOR_ROLES = ("link", "button", "textbox", "searchbox", "checkbox", "radio", "combobox", "heading")
MAX_SEEN = 120


LANDED_JS = """([x, y, id]) => {
    const target = document.querySelector(`[data-at-id="${id}"]`);
    const under = document.elementFromPoint(x, y);
    if (!target || !under) return 'the edge of the window';
    if (under === target || target.contains(under)) return 'hit';
    const label = under.closest('label');
    if (label && label.control === target) return 'hit';
    const words = (under.innerText || under.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ');
    const kind = {A: 'a link', BUTTON: 'a button', INPUT: 'a form field', IMG: 'a picture', LABEL: 'a label'}[under.tagName];
    if (kind) return words ? `${kind} "${words.slice(0, 40)}"` : kind;
    if (!words || under === document.body || under === document.documentElement) return 'an empty part of the page';
    return `the text "${words.slice(0, 40)}${words.length > 40 ? '…' : ''}"`;
}"""


@dataclass
class Action:
    action: str
    element_id: int = -1
    text: str = ""
    thought: str = ""


@dataclass
class Perception:
    text: str  # what the visitor perceives, written for the model
    image: bytes | None = None  # optional screenshot (JPEG)
    elements: dict = field(default_factory=dict)  # id -> Element, for pointer visitors


class Persona:
    key = ""
    name = ""
    emoji = ""
    summary = ""  # one line for the report
    profile = ""  # how the visitor behaves, given to the model
    data = {}  # what the visitor types in forms
    actions = POINTER_ACTIONS
    sees_screen = True

    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.last = None  # what the last action looked like, for the replay video

    # ---- perception -------------------------------------------------------
    def element_text(self, el):
        return el.text

    def perceive(self, page):
        elements = [el for el in page_tools.list_elements(page) if el.in_view][:MAX_SEEN]
        lines = [el.describe(self.element_text(el)) for el in elements]
        above, below = page_tools.scroll_state(page)
        hint = []
        if above:
            hint.append("There is more page above (scroll_up).")
        if below:
            hint.append("There is more page below (scroll_down).")
        return Perception(text=f"Page: {page.title()}\nElements you can see on the screen, top to bottom:\n"
                               + "\n".join(lines) + ("\n" + " ".join(hint) if hint else "")
                               + "\n\n(The picture shows your screen. Use it to recognise icons.)",
                          image=page.screenshot(type="jpeg", quality=45) if self.sees_screen else None,
                          elements={el.id: el for el in elements})

    # ---- actions ----------------------------------------------------------
    def click_point(self, el):
        return el.center

    def execute(self, page, act, perception):
        """Run one action. Returns a short sentence describing what happened."""
        self.last = None
        if act.action == "press_enter":
            page.keyboard.press("Enter")
            return "you pressed Enter"
        if act.action in ("scroll_down", "scroll_up"):
            page.mouse.wheel(0, 550 if act.action == "scroll_down" else -550)
            page.wait_for_timeout(300)
            return f"you scrolled {act.action.split('_')[1]}"
        if act.action in ("click", "type_text"):
            el = perception.elements.get(act.element_id)
            if el is None:
                return f"there is no element [{act.element_id}] on the screen"
            box = page_tools.element_box(page, el.id)
            if box:  # the page may have moved: aim at where the element is now
                el.x, el.y, el.w, el.h = box["x"], box["y"], box["width"], box["height"]
            x, y = self.click_point(el)
            landed = self._landed_on(page, el.id, x, y)
            hit = landed == "hit"
            self.last = {"shot": page.screenshot(type="jpeg", quality=70), "point": (x, y),
                         "box": (el.x, el.y, el.w, el.h), "hit": hit}
            page.mouse.click(x, y)
            off = self._distance(el, x, y)
            if hit:
                miss = ""
            elif off < 0.5:  # aimed right, but something lies on top of the element
                miss = f" but your click did not reach it: {landed} is on top of it (close or move that first)"
            else:
                miss = f" but your click missed: it landed {max(1, round(off))}px away from it, on {landed}"
            if act.action == "click":
                page.wait_for_timeout(150)
                return f"you clicked on [{el.id}]{miss}{self._focus_note(page, el.id)}"
            page.keyboard.press("ControlOrMeta+a")
            page.keyboard.type(act.text)
            return f'you clicked on [{el.id}] and typed "{act.text}"{miss}'
        return f"unknown action {act.action}"

    @staticmethod
    def _landed_on(page, el_id, x, y):
        """What is really under the pointer: 'hit' when it is the element, a part of it or its <label>;
        otherwise a short description of what the click falls on (a cookie banner, the page background...)."""
        try:
            return page.evaluate(LANDED_JS, [x, y, el_id])
        except Exception:
            return "hit"

    @staticmethod
    def _focus_note(page, el_id):
        """Tell the visitor what the click did, like a cursor blinking in a box would."""
        try:
            kind = page.evaluate("""() => { const a = document.activeElement; if (!a) return '';
                const t = (a.type || '').toLowerCase();
                if (a.tagName === 'TEXTAREA' || a.isContentEditable ||
                    (a.tagName === 'INPUT' && !['checkbox','radio','button','submit','image','file'].includes(t)))
                    return 'text'; return ''; }""")
        except Exception:
            return ""
        if kind == "text":
            return (f"; the cursor is now blinking in this text box. To write in it, use type_text "
                    f"with element_id {el_id} (clicking it again changes nothing)")
        return ""

    @staticmethod
    def _distance(el, x, y):
        dx = max(el.x - x, 0, x - (el.x + el.w))
        dy = max(el.y - y, 0, y - (el.y + el.h))
        return math.hypot(dx, dy)


class Sarah(Persona):
    key = "sarah"
    name = "Sarah"
    emoji = "👁️"
    summary = "blind, uses a screen reader and the keyboard only"
    profile = (
        "You are Sarah, 34, blind since birth. You use a screen reader and only the keyboard: "
        "Tab moves to the next element, Shift+Tab to the previous one, Enter activates buttons and links, "
        "Space ticks checkboxes, the Down and Up arrows change the choice in a drop-down list or a group of "
        "radio buttons, and you can type into the focused text field. Like any screen reader user, "
        "you can also open the list of links, buttons, fields and headings and jump straight to one "
        "(jump_to, with text like 'link: Contact' or 'button: Search'); unnamed elements are not in that list. "
        "You cannot see the screen or use a mouse. You only know what the screen reader announces. "
        "If after going through the whole page twice you still cannot find a way to finish, you give up."
    )
    data = {"full name": "Sarah Miller", "email": "sarah@example.com", "date of birth": "1990-06-02"}
    actions = KEYBOARD_ACTIONS

    def perceive(self, page):
        page_tools.list_elements(page)  # tags elements so the runner can follow the focus
        tree = page_tools.aria_tree(page)
        focus = page_tools.focused_description(page)
        return Perception(text=f"The screen reader reads this page as:\n{tree}\n\nFocused element now: {focus}")

    def execute(self, page, act, perception):
        outcome = self._execute(page, act)
        focus = page.locator(":focus")
        box = None
        try:
            box = focus.first.bounding_box() if focus.count() else None
        except Exception:
            pass
        self.last = {"focus": (box["x"], box["y"], box["width"], box["height"]) if box else None,
                     "announce": page_tools.focused_description(page)}
        return outcome

    def _execute(self, page, act):
        keys = {"press_tab": "Tab", "press_shift_tab": "Shift+Tab", "press_enter": "Enter", "press_space": "Space",
                "press_down": "ArrowDown", "press_up": "ArrowUp"}
        if act.action in ("press_down", "press_up") and self._step_select(page, 1 if act.action == "press_down" else -1):
            return f"you pressed {keys[act.action]}; focus is now on: {page_tools.focused_description(page)}"
        if act.action in keys:
            page.keyboard.press(keys[act.action])
            return f"you pressed {keys[act.action]}; focus is now on: {page_tools.focused_description(page)}"
        if act.action == "jump_to":
            return self.jump_to(page, act.text)
        if act.action == "type_text":
            if page.locator(":focus").count() == 0:
                return "nothing is focused, your typing went nowhere"
            page.keyboard.press("ControlOrMeta+a")
            page.keyboard.type(act.text)
            return f'you typed "{act.text}" into: {page_tools.focused_description(page)}'
        return f"you cannot do {act.action} with a keyboard"

    @staticmethod
    def _step_select(page, delta):
        """Arrow keys on a closed drop-down list choose the next option and fire 'change', as with a screen
        reader on Windows (headless Chromium on a Mac would open the list instead)."""
        try:
            return page.evaluate("""d => { const e = document.activeElement;
                if (!e || e.tagName !== 'SELECT') return false;
                const i = Math.max(0, Math.min(e.options.length - 1, e.selectedIndex + d));
                if (i !== e.selectedIndex) { e.selectedIndex = i;
                    e.dispatchEvent(new Event('input', {bubbles: true}));
                    e.dispatchEvent(new Event('change', {bubbles: true})); }
                return true; }""", delta)
        except Exception:
            return False

    @staticmethod
    def jump_to(page, target):
        """Screen reader 'elements list' (rotor): jump to a named link, button, field or heading.
        Elements with no name or no role do not appear in that list, like with a real screen reader."""
        role, _, name = target.partition(":")
        role, name = role.strip().lower(), name.strip().strip('"')
        if role not in ROTOR_ROLES or not name:
            return f'jump_to needs "role: name", with role in {", ".join(ROTOR_ROLES)}'
        family = {"textbox": ("textbox", "searchbox", "combobox"), "searchbox": ("searchbox", "textbox", "combobox"),
                  "combobox": ("combobox", "textbox", "searchbox"), "button": ("button", "link"),
                  "link": ("link", "button")}.get(role, (role,))
        loc = None
        for r in family:
            candidate = page.get_by_role(r, name=name)
            if candidate.count():
                loc, role = candidate, r
                break
        if loc is None:
            return f'the screen reader list has no {role} named "{name}"'
        el = loc.first
        if role == "heading":
            el.evaluate("e => { if (!e.hasAttribute('tabindex')) e.setAttribute('tabindex', '-1'); }")
        el.focus()
        return f"you jumped to: {page_tools.focused_description(page)}"


class George(Persona):
    key = "george"
    name = "George"
    emoji = "👴"
    summary = "78 years old, low vision"
    profile = (
        "You are George, 78, retired. Your eyesight is poor: the screen looks blurry and pale text is "
        "impossible for you to read. You use a mouse, slowly. You never type into a box whose label you "
        "cannot read, even if you could guess from its position: you are afraid of making mistakes with "
        "your bank. If you cannot understand what to do, you give up."
    )
    sees_screen = False  # George gets his own, blurred picture
    view_blur = 2.2  # how his screen is drawn in the live view and the replays
    data = {"full name": "George Wilson", "email": "george.w@example.com", "date of birth": "1948-02-14"}

    def element_text(self, el):
        large = el.font >= 18.5
        if el.text and el.tag not in ("input", "textarea", "select") and el.contrast < (3 if large else 4.5):
            return "[pale text you cannot read]"
        return el.text

    def perceive(self, page):
        perception = super().perceive(page)
        # Show the page as George sees it: blurred, and pale texts fade into the background.
        pale = [el.id for el in perception.elements.values() if self.element_text(el).startswith("[pale")]
        page.evaluate("""ids => {
            for (const id of ids) {
                const e = document.querySelector(`[data-at-id="${id}"]`);
                if (e) { e.dataset.atColor = e.style.color; e.style.color = 'transparent'; }
            }
            const s = document.createElement('style'); s.id = 'at-lowvision';
            s.textContent = 'html { filter: blur(1.8px) !important; }';
            document.head.appendChild(s);
        }""", pale)
        perception.image = page.screenshot(type="jpeg", quality=45)
        page.evaluate("""() => {
            document.getElementById('at-lowvision')?.remove();
            for (const e of document.querySelectorAll('[data-at-color]')) { e.style.color = e.dataset.atColor; delete e.dataset.atColor; }
        }""")
        perception.text = perception.text.replace("\n\n(The picture shows your screen. Use it to recognise icons.)", "")
        perception.text += ("\n\n(The picture shows the page as you see it. "
                            "Text boxes do not tell you what they are for: only their labels do.)")
        return perception


class Mike(Persona):
    key = "mike"
    name = "Mike"
    emoji = "✋"
    summary = "hand tremor, clicks are imprecise"
    profile = (
        "You are Mike, 52, with a hand tremor (Parkinson's disease). You can read everything, "
        "but your clicks land a few pixels away from where you aim. Small targets are very hard for you. "
        "If the same click misses three times, you give up."
    )
    data = {"full name": "Mike Johnson", "email": "mike.j@example.com", "date of birth": "1972-11-20"}
    # Each click lands this far from the aimed point, in a random direction. Calibrated on WCAG 2.5.8:
    # a 24 x 24 px target is always hit (11 < 12), a target under 9 x 9 px is never hit (7.5 > 4.5 * sqrt 2 = 6.4).
    # A real tremor sometimes gets lucky, but a verdict that changes from one run to the next is useless.
    tremor = (7.5, 11.0)

    def click_point(self, el):
        x, y = el.center
        angle = self.rng.uniform(0, 2 * math.pi)
        radius = self.rng.uniform(*self.tremor)
        return x + radius * math.cos(angle), y + radius * math.sin(angle)


class Emma(Persona):
    key = "emma"
    name = "Emma"
    emoji = "📖"
    summary = "dyslexia, reads short and simple sentences only"
    profile = (
        "You are Emma, 23, with severe dyslexia. You can see and click normally, but long sentences, "
        "jargon and technical codes make no sense to you. You write dates the way you learned at school "
        "(day/month/year). If an error message does not tell you in simple words what to change, you give up."
    )
    data = {"full name": "Emma Brown", "email": "emma.b@example.com", "date of birth": "12/03/2001"}


ALL = {p.key: p for p in (Sarah, George, Mike, Emma)}
