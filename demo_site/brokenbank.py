"""BrokenBank: a tiny sign-up site used to demo AccessTwin.

Two versions of the same form are served:
  /broken  -> four hidden accessibility traps (one per AccessTwin visitor)
  /fixed   -> the same form with the four traps repaired

The pages are written as Python strings so the whole project stays in Python.

Run it:  python -m demo_site.brokenbank   (then open http://127.0.0.1:5001/broken)
"""

import re

from flask import Flask, request

STYLE = """
body { font-family: Arial, sans-serif; background: #f4f6fb; margin: 0; }
.card { max-width: 420px; margin: 40px auto; background: #fff; padding: 28px 32px;
        border-radius: 12px; box-shadow: 0 4px 16px rgba(0,0,0,0.08); }
h1 { color: #14213d; font-size: 26px; margin: 0 0 6px; }
.field { margin: 16px 0; }
.field input[type=text], .field input[type=email], .field input[type=password] {
        width: 100%; padding: 10px; font-size: 16px; box-sizing: border-box;
        border: 1px solid #9aa3b5; border-radius: 6px; }
.error { color: #b00020; font-weight: bold; margin: 12px 0; }
"""

BROKEN_STYLE = STYLE + """
.label-pale { color: #d4d4d4; font-size: 13px; }
.tiny { width: 9px; height: 9px; margin: 0; }
.icon-btn { display: inline-block; background: #2563eb; border-radius: 50%;
            width: 48px; height: 48px; cursor: pointer; }
"""

FIXED_STYLE = STYLE + """
label { color: #1f2937; font-size: 16px; font-weight: bold; display: block; margin-bottom: 4px; }
.check { width: 28px; height: 28px; vertical-align: middle; margin-right: 8px; }
.check-row label { display: inline; font-weight: normal; }
.hint { color: #374151; font-size: 15px; margin: 4px 0 0; }
button { background: #2563eb; color: #fff; border: 0; border-radius: 8px;
         font-size: 18px; padding: 12px 24px; cursor: pointer; }
"""


def page(title, style, body):
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{style}</style></head>"
        f"<body><main class='card'>{body}</main></body></html>"
    )


def broken_form(error=""):
    # Trap 1 (Sarah): the submit "button" is a div with an icon: no name, not reachable with Tab.
    # Trap 2 (George): the field labels are very pale grey on white (contrast far too low).
    # Trap 3 (Mike): the required "accept terms" checkbox is 9 x 9 pixels.
    # Trap 4 (Emma): a wrong date gives a cryptic technical error.
    err = f"<p class='error' role='alert'>{error}</p>" if error else ""
    body = f"""
    <h1>Open your BrokenBank account</h1>
    {err}
    <form method="post" action="/broken">
      <div class="field"><span class="label-pale">Full name</span>
        <input type="text" name="name" aria-label="Full name"></div>
      <div class="field"><span class="label-pale">Email</span>
        <input type="email" name="email" aria-label="Email"></div>
      <div class="field"><span class="label-pale">Date of birth</span>
        <input type="text" name="dob" aria-label="Date of birth"></div>
      <div class="field"><input class="tiny" type="checkbox" name="terms" id="terms" aria-label="I accept the terms">
        <span style="font-size:13px">I accept the terms</span></div>
      <div class="icon-btn" onclick="document.forms[0].requestSubmit()">
        <svg width="48" height="48" viewBox="0 0 48 48"><path d="M18 14 L30 24 L18 34" stroke="#fff" stroke-width="4" fill="none"/></svg>
      </div>
    </form>"""
    return page("BrokenBank - sign up", BROKEN_STYLE, body)


def fixed_form(error=""):
    err = f"<p class='error' role='alert'>{error}</p>" if error else ""
    body = f"""
    <h1>Open your BrokenBank account</h1>
    {err}
    <form method="post" action="/fixed">
      <div class="field"><label for="name">Full name</label>
        <input type="text" id="name" name="name"></div>
      <div class="field"><label for="email">Email</label>
        <input type="email" id="email" name="email"></div>
      <div class="field"><label for="dob">Date of birth</label>
        <input type="text" id="dob" name="dob" aria-describedby="dob-hint">
        <p class="hint" id="dob-hint">Write it like this: 12/03/1990 (day/month/year).</p></div>
      <div class="field check-row"><input class="check" type="checkbox" id="terms" name="terms">
        <label for="terms">I accept the terms</label></div>
      <button type="submit">Create my account</button>
    </form>"""
    return page("BrokenBank - sign up", FIXED_STYLE, body)


DATE_STRICT = re.compile(r"^\d{4}-\d{2}-\d{2}$")  # the broken site only accepts 1990-03-12
DATE_FRIENDLY = re.compile(r"^\s*(\d{1,2})[/.\- ](\d{1,2})[/.\- ](\d{4})\s*$|^\s*\d{4}-\d{2}-\d{2}\s*$")


def welcome(name, style):
    return page("Welcome", style, f"<h1>Welcome to BrokenBank, {name}!</h1><p>Your account is ready.</p>")


def create_app():
    app = Flask(__name__)

    @app.get("/")
    def home():
        return page("BrokenBank", STYLE, "<h1>BrokenBank demo</h1>"
                    "<p><a href='/broken'>Broken version</a> | <a href='/fixed'>Fixed version</a></p>")

    @app.route("/broken", methods=["GET", "POST"])
    def broken():
        if request.method == "GET":
            return broken_form()
        f = request.form
        if not (f.get("name") and f.get("email")):
            return broken_form("ERR_422: payload incomplete")
        if not DATE_STRICT.match(f.get("dob", "")):
            return broken_form("Error 0x3F: validation_failed(field=dob, fmt=ISO8601)")
        if not f.get("terms"):
            return broken_form("ERR_409: constraint terms violated")
        return welcome(f.get("name"), STYLE)

    @app.route("/fixed", methods=["GET", "POST"])
    def fixed():
        if request.method == "GET":
            return fixed_form()
        f = request.form
        if not (f.get("name") and f.get("email")):
            return fixed_form("Please fill in your full name and your email.")
        if not DATE_FRIENDLY.match(f.get("dob", "")):
            return fixed_form("We could not read your date of birth. Please write it like 12/03/1990.")
        if not f.get("terms"):
            return fixed_form("Please tick the box to accept the terms.")
        return welcome(f.get("name"), STYLE)

    return app


def is_running(port=5001):
    import socket

    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_in_background(port=5001):
    """Start BrokenBank inside this process (used by the app's "Try the demo" button). Does nothing if it is
    already running. Returns True once the site answers."""
    import threading
    import time

    from werkzeug.serving import make_server

    if is_running(port):
        return True
    server = make_server("127.0.0.1", port, create_app(), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True, name="brokenbank").start()
    for _ in range(50):
        if is_running(port):
            return True
        time.sleep(0.1)
    return False


if __name__ == "__main__":
    create_app().run(port=5001)
