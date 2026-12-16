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
            "text": {"type": "string", "description": "Text to type for type_text, else empty."},
        },
        "required": ["thought", "action", "element_id", "text"],
        "additionalProperties": False,
    }


class ClaudeBrain:
    """Role-plays a visitor with Claude. Needs ANTHROPIC_API_KEY (in .env) or `ant auth login`."""

    def __init__(self, persona, task, model=None):
        import anthropic  # imported here so the offline mode works without the package

        self.client = anthropic.Anthropic()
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
            "Use 'give_up' when this person would really give up, and say why in 'thought'."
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
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4000,
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": content}],
            output_config={"effort": config.EFFORT, "format": {"type": "json_schema", "schema": _schema(self.persona.actions)}},
        )
        self.usage["input_tokens"] += response.usage.input_tokens
        self.usage["output_tokens"] += response.usage.output_tokens
        if response.stop_reason == "refusal":
            return Action("give_up", thought="(the model declined this step)")
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return Action("give_up", thought="(the model answered something that is not an action)")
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
