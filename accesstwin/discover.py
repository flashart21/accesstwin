"""Finds what real visitors would want to do on a website: search, contact, sign up, read prices...
Each task then becomes a journey that every visitor tries."""

import re
from dataclasses import dataclass

from . import config
from .site import dismiss_cookies, open_page, settle

PAGE_SUMMARY_JS = r"""
() => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const links = [...document.querySelectorAll('a[href]')].filter(vis)
     .map(a => (a.innerText || a.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim()).filter(Boolean);
  const heads = [...document.querySelectorAll('h1,h2,h3')].filter(vis).map(h => h.innerText.replace(/\s+/g, ' ').trim());
  const fields = [...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(vis)
     .map(i => i.placeholder || i.getAttribute('aria-label') || i.name || i.type);
  const buttons = [...document.querySelectorAll('button,[role=button],input[type=submit]')].filter(vis)
     .map(b => (b.innerText || b.value || b.getAttribute('aria-label') || '').trim()).filter(Boolean);
  return {links: [...new Set(links)].slice(0, 80), headings: heads.slice(0, 30),
          fields: fields.slice(0, 30), buttons: [...new Set(buttons)].slice(0, 30)};
}
"""

TASKS_SCHEMA = {
    "type": "object",
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "goal": {"type": "string", "description": "Short instruction for a visitor, e.g. 'Find the opening hours'."},
                    "why": {"type": "string", "description": "Why a real visitor would do this, in one short sentence."},
                },
                "required": ["goal", "why"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["tasks"],
    "additionalProperties": False,
}


@dataclass
class Task:
    goal: str
    why: str = ""


def summarize(page):
    return page.evaluate(PAGE_SUMMARY_JS)


def discover(page, url, n=4, brain="claude"):
    """Open the page and propose up to n tasks a real visitor would try."""
    open_page(page, url)
    settle(page)
    dismiss_cookies(page)
    info = summarize(page)
    if brain == "claude":
        tasks = _with_claude(page.title(), url, info, n)
        if tasks:
            return tasks
    return _with_rules(info, n)


def _with_claude(title, url, info, n):
    import anthropic

    from .brain import ask_json

    text = (f"Website: {url}\nTitle: {title}\nHeadings: {info['headings']}\nLinks: {info['links']}\n"
            f"Form fields: {info['fields']}\nButtons: {info['buttons']}")
    data, _ = ask_json(
        anthropic.Anthropic(), config.MODEL,
        f"You plan accessibility tests. Propose the {n} most important things a real visitor comes to do on this "
        "website, that can be done in a few steps without an account, without paying and without real personal "
        "data (searching, finding information, a contact or sign-up form is fine: forms are stopped before "
        "sending). Write each goal as a short, concrete instruction in English.",
        [{"type": "text", "text": text}], TASKS_SCHEMA, max_tokens=3000)
    if not data:
        return []
    return [Task(t["goal"], t["why"]) for t in data["tasks"][:n]]


RULES = [
    (re.compile(r"contact", re.I), "Find how to contact them", "People often need to reach the organisation."),
    (re.compile(r"price|pricing|tarif|plans?", re.I), "Find the prices", "Visitors compare prices before buying."),
    (re.compile(r"sign ?up|register|create account|open (an )?account", re.I), "Start creating an account",
     "Sign-up is the door to the service."),
    (re.compile(r"hours|horaires|opening", re.I), "Find the opening hours", "A common practical question."),
]


def _with_rules(info, n):
    tasks = []
    if any(re.search(r"search|recherche|query|q$", f or "", re.I) for f in info["fields"]):
        tasks.append(Task("Search the site for 'help'", "Searching is the fastest way to find anything."))
    all_text = " ".join(info["links"] + info["buttons"])
    for rx, goal, why in RULES:
        if rx.search(all_text):
            tasks.append(Task(goal, why))
    return tasks[:n] or [Task("Find the main information on this page", "Every visitor needs this.")]
