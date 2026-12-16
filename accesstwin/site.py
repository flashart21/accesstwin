"""Helpers to visit real websites safely: cookie banners and safe mode."""

import re
from urllib.parse import urlparse

COOKIE_WORDS = re.compile(
    r"^(accept( all)?( cookies)?|allow( all)?( cookies)?|agree|i agree|got it|ok(ay)?|"
    r"j'accepte|tout accepter|accepter( tout)?|aceptar( todo)?|alle akzeptieren|akzeptieren)$", re.I)


def dismiss_cookies(page):
    """Close a cookie banner if there is one, so every visitor starts from the real page.
    (A banner that is hard to close is an accessibility problem too, but it is not what we test here.)"""
    for role in ("button", "link"):
        try:
            loc = page.get_by_role(role, name=COOKIE_WORDS)
            if loc.count():
                loc.first.click(timeout=2000)
                page.wait_for_timeout(400)
                return True
        except Exception:
            continue
    return False


def is_local(url):
    host = urlparse(url).hostname or ""
    return host in ("localhost", "127.0.0.1", "0.0.0.0") or host.endswith(".local")


class SafeMode:
    """On real websites, never send anything: requests that would submit data are stopped.
    The visitor reached the end of the journey, the site receives nothing."""

    def __init__(self):
        self.stopped = []

    def install(self, context):
        context.route("**/*", self._route)

    def _route(self, route):
        req = route.request
        if req.method not in ("GET", "HEAD", "OPTIONS") and req.resource_type in ("document", "xhr", "fetch", "form"):
            self.stopped.append(f"{req.method} {req.url[:120]}")
            route.abort()
        else:
            route.continue_()
