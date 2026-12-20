"""The 'brain' of a visitor: given what the visitor perceives, choose the next action.

ClaudeBrain   asks Claude (Anthropic API) to role-play the visitor.
ScriptedBrain follows simple rules. It needs no API key: useful for tests and offline demos.
"""

import base64
import json
import re

from . import config
from .personas import Action

HISTORY_SHOWN = 8


def _schema(actions):
    return {
        "type": "object",
        "properties": {
            "thought": {"type": "string", "description": "What you think, in one short sentence, in first person."},
            "action": {"type": "string", "enum": actions},
            "element_id": {"type": "integer", "description": "Element number for click / type_text, else -1."},
            "text": {"type": "string", "description": "Text to type for type_text, 'role: name' for jump_to, else empty."},
        },
        "required": ["thought", "action", "element_id", "text"],
        "additionalProperties": False,
    }


def ask_json(client, model, system, content, schema, max_tokens=4000):
    """One Claude call that must answer with JSON matching `schema`. Returns (dict or None, usage)."""
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": content}],
        output_config={"effort": config.EFFORT, "format": {"type": "json_schema", "schema": schema}},
    )
    usage = (response.usage.input_tokens, response.usage.output_tokens)
    if response.stop_reason == "refusal":
        return None, usage
    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        return json.loads(text), usage
    except json.JSONDecodeError:
        return None, usage


JUDGE_SCHEMA = {
    "type": "object",
    "properties": {"reached": {"type": "boolean"}, "evidence": {"type": "string"}, "reason": {"type": "string"}},
    "required": ["reached", "evidence", "reason"],
    "additionalProperties": False,
}


def _norm(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def judge(goal, url, title, text, model=None):
    """Independent check: does this page show that the goal was reached? Returns (bool, reason).
    The judge must quote the words of the page that prove it; a quote that is not on the page is refused."""
    import anthropic

    data, _ = ask_json(
        anthropic.Anthropic(max_retries=5, timeout=90), model or config.MODEL,
        "You check the result of a website test. Say if the page proves that the visitor's goal was reached. "
        "Be strict: an unrelated page, an error or a page still asking for input means not reached. "
        "For a goal about finding information, the page must contain that information (or be the page the "
        "goal names). In 'evidence', copy word for word a short passage (5 to 25 words) of the page text that "
        "proves it; leave it empty when not reached.",
        [{"type": "text", "text": f"Goal: {goal}\nURL: {url}\nTitle: {title}\nPage text:\n{text[:12000]}"}],
        JUDGE_SCHEMA, max_tokens=2000)
    if not data:
        return False, "Could not check the result."
    if not data["reached"]:
        return False, data["reason"]
    if not evidence_on_page(data["evidence"], title + " " + text):
        return False, "The judge could not quote the page as proof, so it is not counted as a success."
    return True, data["reason"] + ' Proof on the page: "' + data["evidence"].strip() + '"'


def judge_sent(goal, log, model=None):
    """A visitor's form was sent (and stopped by safe mode). Did they really do the task, knowing what each
    field asked? Returns (bool, reason). The judge must quote the visitor's own log as proof."""
    import anthropic

    text = "\n".join(log)[-12000:]
    data, _ = ask_json(
        anthropic.Anthropic(max_retries=5, timeout=90), model or config.MODEL,
        "You check the result of a website test. A visitor with a disability sent a form. Read their log and "
        "say if they knew what they were sending: for each field or question they filled in, they could tell "
        "what it asked. Not reached when they guessed what an unnamed field was for, typed into a field they "
        "could not identify, or sent the form without filling in anything at all. Skipping an optional or a "
        "single question is fine: the question is whether the form was sent blindly. "
        "In 'evidence', copy word for word a short passage (5 to 25 words) of the log that shows it.",
        [{"type": "text", "text": f"Task: {goal}\nVisitor's log:\n{text}"}], JUDGE_SCHEMA, max_tokens=2000)
    if not data:
        return True, ""  # no answer from the check: keep the plain result
    if data["reached"]:
        return True, data["reason"]
    if not evidence_on_page(data["evidence"], text):
        return True, ""  # a "no" without proof from the log is not trusted either
    return False, data["reason"] + ' In the log: "' + data["evidence"].strip() + '"'


def _words(text):
    """Lower-case words only: curly quotes, dashes, bullets and line breaks do not matter."""
    return re.findall(r"[^\W_]+", text.lower())


def _contains(words, page):
    return bool(words) and (" " + " ".join(words) + " ") in page


def evidence_on_page(evidence, page_text):
    """Is the judge's quote really on the page? Tolerant of punctuation, of '...' cuts, and of a few words
    at the edges, but never of a made-up sentence."""
    page = " " + " ".join(_words(page_text)) + " "
    quote = _words(evidence)
    if len(" ".join(quote)) < 8:
        return False
    if _contains(quote, page):
        return True
    parts = [_words(p) for p in re.split(r"\.\.\.|\u2026|\[\.\.\.\]", evidence)]
    parts = [p for p in parts if p]
    if len(parts) > 1 and all(len(p) >= 3 for p in parts) and all(_contains(p, page) for p in parts):
        return True
    if not all(f" {w} " in page for w in quote if any(c.isdigit() for c in w)):
        return False  # a price or a date the page does not show is never accepted
    n = len(quote)
    size = max(5, -(-n * 4 // 5))  # a run of 80% of the quote (at least 5 words) is on the page
    return n >= 5 and any(_contains(quote[i:i + size], page) for i in range(n - size + 1))


class ClaudeBrain:
    """Role-plays a visitor with Claude. Needs ANTHROPIC_API_KEY (in .env) or `ant auth login`."""

    def __init__(self, persona, task, model=None):
        import anthropic  # imported here so the offline mode works without the package

        self.client = anthropic.Anthropic(max_retries=5, timeout=90)
        self.model = model or config.MODEL
        self.persona = persona
        self.task = task
        self.usage = {"input_tokens": 0, "output_tokens": 0}
        data = "\n".join(f"- {k}: {v}" for k, v in persona.data.items())
        self.system = (
            "You role-play a real person testing a website, to find accessibility problems. "
            "Stay strictly inside the person's limits: never use information the person could not perceive. "
            "Act like this person would, step by step, one action at a time.\n\n"
            f"{persona.profile}\n\nYour personal details, to use in forms:\n{data}\n\n"
            "Answer with your next action. Use 'done' only when the page clearly confirms the goal is reached. "
            "For a task that asks to find information or a page, the goal is reached as soon as the page you "
            "are on gives that information or is that page: answer 'done' then, do not keep searching for a "
            "better page. A page that only asks you to choose a language is a doorway: choose English and go on. "
            "Never fill in or send a form unless the task asks for it. Never type into a field when you cannot "
            "tell what it asks for: a real person does not guess. "
            "Use 'give_up' when this person would really give up, and say why in 'thought'. "
            "On real websites a safe mode stops forms just before they are sent: if you are told your form "
            "was stopped by safe mode, the goal is reached, answer 'done'."
        )

    def decide(self, perception, history):
        recent = history[-HISTORY_SHOWN:]
        past = "\n".join(f"{s.number}. {s.action_text} -> {s.outcome}" for s in recent) or "(nothing yet)"
        prompt = (
            f"Your goal: {self.task}\n\nWhat you did so far:\n{past}\n\n{perception.text}\n\n"
            f"Allowed actions: {', '.join(self.persona.actions)}."
        )
        content = []
        if perception.image:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                         "data": base64.standard_b64encode(perception.image).decode()}})
        content.append({"type": "text", "text": prompt})
        data, (tin, tout) = ask_json(self.client, self.model, self.system, content, _schema(self.persona.actions))
        self.usage["input_tokens"] += tin
        self.usage["output_tokens"] += tout
        if data is None:
            return Action("give_up", thought="(the model gave no usable action)")
        if data.get("action") not in self.persona.actions:
            return Action("give_up", thought=f"(invalid action {data.get('action')!r})")
        return Action(data["action"], int(data.get("element_id", -1)), data.get("text", ""), data.get("thought", ""))


# ---------------------------------------------------------------------------
# Offline, rule-based brain
# ---------------------------------------------------------------------------

CRYPTIC = re.compile(r"0x[0-9a-f]+|ERR_|_failed|\w+\(\w+=|ISO\d+", re.IGNORECASE)
SUBMIT = re.compile(r"submit|create|continue|sign ?up|open|register|send|next", re.IGNORECASE)


def _value_for(label, data):
    label = label.lower()
    for key, value in data.items():
        words = [w for w in key.split() if len(w) > 2]
        if key in label or any(w in label for w in words if w not in ("full",)):
            return value
    return None


class ScriptedBrain:
    """Simple rules that imitate each visitor. No API key, fully reproducible."""

    def __init__(self, persona, task, model=None):
        self.persona = persona
        self.task = task
        self.filled = set()
        self.tabs_without_progress = 0
        self.misses = {}
        self.usage = {"input_tokens": 0, "output_tokens": 0}

    def decide(self, perception, history):
        last = [s.action_text for s in history[-3:]]
        if len(last) == 3 and len(set(last)) == 1 and not last[0].startswith("press_tab"):
            return Action("give_up", thought="I keep doing the same thing and nothing happens.")
        if self.persona.key == "fatima":
            return self._keyboard(perception)
        return self._pointer(perception, history)

    # Fatima: Tab through the page, fill what is announced, press buttons.
    def _keyboard(self, perception):
        focus = perception.text.split("Focused element now:")[-1].strip()
        alert = re.search(r'alert[^\n]*"?([^"\n]+)"?', perception.text)
        if alert and CRYPTIC.search(alert.group(0)):
            return Action("give_up", thought=f"The screen reader read an error I do not understand: {alert.group(1)}")
        m = re.match(r'- textbox "([^"]*)"', focus)
        if m and m.group(1) not in self.filled:
            value = _value_for(m.group(1), self.persona.data)
            if value:
                self.filled.add(m.group(1))
                self.tabs_without_progress = 0
                return Action("type_text", text=value, thought=f'This is the "{m.group(1)}" field, I type my answer.')
        if focus.startswith("- checkbox") and "[checked]" not in focus:
            self.tabs_without_progress = 0
            return Action("press_space", thought="A checkbox to accept the terms: I tick it with Space.")
        if focus.startswith("- button") or focus.startswith("- link"):
            name = re.search(r'"([^"]*)"', focus)
            if name and SUBMIT.search(name.group(1)):
                return Action("press_enter", thought=f'I found the "{name.group(1)}" button, I press Enter.')
        self.tabs_without_progress += 1
        if self.tabs_without_progress > 14:
            return Action("give_up", thought="I went through the whole page twice and never reached a button to send the form.")
        return Action("press_tab", thought="I move to the next element.")

    # Jean, Karim, Lina: read the visible elements, fill fields by their label, tick, click the button.
    def _pointer(self, perception, history):
        els = list(perception.elements.values())
        texts = [e for e in els if e.text and e.tag not in ("input", "select", "textarea")]
        for e in texts:
            if "err" in e.text.lower() and CRYPTIC.search(e.text):
                return Action("give_up", thought=f'The page says "{e.text}". I do not understand what I must change.')
        label = ""
        for e in els:
            if e.tag in ("span", "label", "p") and e.text:
                label = self.persona.element_text(e)
                continue
            if e.tag == "input" and e.type in ("text", "email", "password", ""):
                if e.id in self.filled:
                    continue
                if label.startswith("[pale"):
                    return Action("give_up", thought="I cannot read what this field is for. I will not guess.")
                value = _value_for(label, self.persona.data)
                if value:
                    self.filled.add(e.id)
                    return Action("type_text", e.id, value, f'I fill "{label}".')
            if e.tag == "input" and e.type == "checkbox" and not e.checked:
                self.misses[e.id] = self.misses.get(e.id, 0) + 1
                if self.misses[e.id] > 3:
                    return Action("give_up", thought="I tried three times, I cannot hit this tiny checkbox.")
                return Action("click", e.id, thought="I tick the box to accept the terms.")
        for e in els:
            if e.clickable and e.tag not in ("input", "select", "textarea", "label"):
                if not e.text or SUBMIT.search(e.text):
                    return Action("click", e.id, thought="I click the button to send the form.")
        return Action("give_up", thought="I do not see how to finish.")


BRAINS = {"claude": ClaudeBrain, "offline": ScriptedBrain}
