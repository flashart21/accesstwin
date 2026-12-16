"""The four virtual visitors. Each one perceives the page and acts on it with different limits."""

import math
import random
from dataclasses import dataclass, field

from . import page_tools

KEYBOARD_ACTIONS = ["press_tab", "press_shift_tab", "press_enter", "press_space", "type_text", "done", "give_up"]
POINTER_ACTIONS = ["click", "type_text", "press_enter", "done", "give_up"]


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

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    # ---- perception -------------------------------------------------------
    def element_text(self, el):
        return el.text

    def perceive(self, page):
        elements = page_tools.list_elements(page)
        lines = [el.describe(self.element_text(el)) for el in elements]
        return Perception(text="Elements you can see, top to bottom:\n" + "\n".join(lines),
                          elements={el.id: el for el in elements})

    # ---- actions ----------------------------------------------------------
    def click_point(self, el):
        return el.center

    def execute(self, page, act, perception):
        """Run one action. Returns a short sentence describing what happened."""
        if act.action == "press_enter":
            page.keyboard.press("Enter")
            return "you pressed Enter"
        if act.action in ("click", "type_text"):
            el = perception.elements.get(act.element_id)
            if el is None:
                return f"there is no element [{act.element_id}]"
            x, y = self.click_point(el)
            page.mouse.click(x, y)
            hit = el.x <= x <= el.x + el.w and el.y <= y <= el.y + el.h
            miss = "" if hit else f" but your click missed: it landed {self._distance(el, x, y):.0f}px away from it"
            if act.action == "click":
                return f"you clicked on [{el.id}]{miss}"
            page.keyboard.press("ControlOrMeta+a")
            page.keyboard.type(act.text)
            return f'you clicked on [{el.id}] and typed "{act.text}"{miss}'
        return f"unknown action {act.action}"

    @staticmethod
    def _distance(el, x, y):
        dx = max(el.x - x, 0, x - (el.x + el.w))
        dy = max(el.y - y, 0, y - (el.y + el.h))
        return math.hypot(dx, dy)


class Fatima(Persona):
    key = "fatima"
    name = "Fatima"
    emoji = "👁️"
    summary = "blind, uses a screen reader and the keyboard only"
    profile = (
        "You are Fatima, 34, blind since birth. You use a screen reader and only the keyboard: "
        "Tab moves to the next element, Shift+Tab to the previous one, Enter activates buttons and links, "
        "Space ticks checkboxes, and you can type into the focused text field. "
        "You cannot see the screen or use a mouse. You only know what the screen reader announces. "
        "If after going through the whole page twice you still cannot find a way to finish, you give up."
    )
    data = {"full name": "Fatima Zahra", "email": "fatima@example.com", "date of birth": "1990-06-02"}
    actions = KEYBOARD_ACTIONS

    def perceive(self, page):
        page_tools.list_elements(page)  # tags elements so the runner can follow the focus
        tree = page_tools.aria_tree(page)
        focus = page_tools.focused_description(page)
        return Perception(text=f"The screen reader reads this page as:\n{tree}\n\nFocused element now: {focus}")

    def execute(self, page, act, perception):
        keys = {"press_tab": "Tab", "press_shift_tab": "Shift+Tab", "press_enter": "Enter", "press_space": "Space"}
        if act.action in keys:
            page.keyboard.press(keys[act.action])
            return f"you pressed {keys[act.action]}; focus is now on: {page_tools.focused_description(page)}"
        if act.action == "type_text":
            if page.locator(":focus").count() == 0:
                return "nothing is focused, your typing went nowhere"
            page.keyboard.press("ControlOrMeta+a")
            page.keyboard.type(act.text)
            return f'you typed "{act.text}" into: {page_tools.focused_description(page)}'
        return f"you cannot do {act.action} with a keyboard"


class Jean(Persona):
    key = "jean"
    name = "Jean"
    emoji = "👴"
    summary = "78 years old, low vision"
    profile = (
        "You are Jean, 78, retired. Your eyesight is poor: the screen looks blurry and pale text is "
        "impossible for you to read. You use a mouse, slowly. You never type into a box whose label you "
        "cannot read, even if you could guess from its position: you are afraid of making mistakes with "
        "your bank. If you cannot understand what to do, you give up."
    )
    data = {"full name": "Jean Tremblay", "email": "jean.t@example.com", "date of birth": "1948-02-14"}

    def element_text(self, el):
        large = el.font >= 18.5
        if el.text and el.tag not in ("input", "textarea", "select") and el.contrast < (3 if large else 4.5):
            return "[pale text you cannot read]"
        return el.text

    def perceive(self, page):
        perception = super().perceive(page)
        # Show the page as Jean sees it: blurred, and pale texts fade into the background.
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
        perception.text += ("\n\n(The picture shows the page as you see it. "
                            "Text boxes do not tell you what they are for: only their labels do.)")
        return perception


class Karim(Persona):
    key = "karim"
    name = "Karim"
    emoji = "✋"
    summary = "hand tremor, clicks are imprecise"
    profile = (
        "You are Karim, 52, with a hand tremor (Parkinson's disease). You can read everything, "
        "but your clicks land a few pixels away from where you aim. Small targets are very hard for you. "
        "If the same click misses three times, you give up."
    )
    data = {"full name": "Karim Benali", "email": "karim.b@example.com", "date of birth": "1972-11-20"}
    tremor = (5.0, 11.0)  # pixels: each click lands this far from the aimed point, in a random direction

    def click_point(self, el):
        x, y = el.center
        angle = self.rng.uniform(0, 2 * math.pi)
        radius = self.rng.uniform(*self.tremor)
        return x + radius * math.cos(angle), y + radius * math.sin(angle)


class Lina(Persona):
    key = "lina"
    name = "Lina"
    emoji = "📖"
    summary = "dyslexia, reads short and simple sentences only"
    profile = (
        "You are Lina, 23, with severe dyslexia. You can see and click normally, but long sentences, "
        "jargon and technical codes make no sense to you. You write dates the way you learned at school "
        "(day/month/year). If an error message does not tell you in simple words what to change, you give up."
    )
    data = {"full name": "Lina Amrani", "email": "lina.a@example.com", "date of birth": "12/03/2001"}


ALL = {p.key: p for p in (Fatima, Jean, Karim, Lina)}
