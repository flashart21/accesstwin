"""Helpers to visit real websites safely: cookie banners and safe mode."""

import re
from urllib.parse import urlparse

# Refusing is tried first: it is the private choice, and the page looks the same afterwards.
COOKIE_REFUSE = re.compile(
    r"^(reject|refuse|decline|deny)( all| additional| optional| non-essential)?( cookies)?$|"
    r"^(use |accept )?(only )?(necessary|essential|required) cookies( only)?$|^continue without accepting$|"
    r"^(tout )?refuser( tout)?$|^continuer sans accepter$|^rechazar( todo)?$|^alle ablehnen$", re.I)
COOKIE_ACCEPT = re.compile(
    r"^(accept|allow)( all| additional)?( cookies)?$|^(agree|i agree|got it|ok(ay)?|understood)$|"
    r"^(j'accepte|tout accepter|accepter( tout)?|aceptar( todo)?|alle akzeptieren|akzeptieren)$", re.I)


def dismiss_cookies(page):
    """Close a cookie banner if there is one, so every visitor starts from the real page.
    (A banner that is hard to close is an accessibility problem too, but it is not what we test here.)"""
    for words in (COOKIE_REFUSE, COOKIE_ACCEPT):
        for role in ("button", "link"):
            try:
                loc = page.get_by_role(role, name=words)
                if loc.count() and loc.first.is_visible():
                    loc.first.click(timeout=2000)
                    page.wait_for_timeout(400)
                    hide = page.get_by_role("button", name=re.compile(r"^hide (this )?(cookie )?message$", re.I))
                    if hide.count() and hide.first.is_visible():  # GOV.UK style: "You've rejected... Hide"
                        hide.first.click(timeout=2000)
                    return True
            except Exception:
                continue
    return False


def settle(page, max_wait_ms=5000):
    """Wait until the page has really appeared: many sites show a splash screen or a blank page
    while scripts load. A visitor would wait a few seconds too."""
    try:
        page.wait_for_load_state("load", timeout=8000)
    except Exception:
        pass
    if max_wait_ms > 0:
        try:
            page.wait_for_load_state("networkidle", timeout=min(3000, max_wait_ms))
        except Exception:
            pass
    waited = 0
    while waited < max_wait_ms:
        try:
            visible = page.evaluate("""() => { const b = document.body; if (!b) return 0;
                const st = getComputedStyle(b);
                if (st.opacity === '0' || st.visibility === 'hidden') return 0;
                if (document.querySelector('input:not([type=hidden]), textarea, select')) return 999;
                return b.innerText.trim().length; }""")
        except Exception:
            visible = 0
        if visible > 40:
            break
        page.wait_for_timeout(500)
        waited += 500
    page.wait_for_timeout(300)


NETWORK_ERROR = re.compile(r"net::ERR_(NAME_NOT_RESOLVED|CONNECTION_\w+|INTERNET_DISCONNECTED|NETWORK_CHANGED|"
                           r"TIMED_OUT|ADDRESS_UNREACHABLE|SSL_PROTOCOL_ERROR|HTTP2_PROTOCOL_ERROR|EMPTY_RESPONSE)|"
                           r"Timeout \d+ms exceeded")


def open_page(page, url, attempts=4, wait_ms=(2000, 6000, 15000)):
    """page.goto, but a short network hiccup (DNS, reset connection, slow first byte) is retried:
    one lost packet must not turn a whole visit into an error."""
    for attempt in range(attempts):
        try:
            return page.goto(url, timeout=45000)
        except Exception as exc:
            if attempt == attempts - 1 or not NETWORK_ERROR.search(str(exc)) or is_local(url):
                raise
            page.wait_for_timeout(wait_ms[min(attempt, len(wait_ms) - 1)])


def is_local(url):
    host = urlparse(url).hostname or ""
    return host in ("localhost", "127.0.0.1", "0.0.0.0") or host.endswith(".local")


TRACKING = re.compile(r"analytics|collect|track|beacon|telemetry|metrics|pixel|gtm|/log|/rum|stats|"
                      r"doubleclick|facebook|hotjar|clarity|newrelic|sentry|datadog", re.I)

BLOCK_PAGE = re.compile(r"access denied|you don.t have permission to access|attention required|"
                        r"verify (that )?you are (a )?human|are you a robot|just a moment|captcha|"
                        r"request (was )?(blocked|rejected)|the requested url was rejected|url you requested has been blocked|"
                        r"^403 forbidden|too many requests|unusual traffic", re.I)


def _site(host):
    return ".".join((host or "").split(".")[-2:])


def refused_by_site(page):
    """True when the page is a bot-protection wall, not the real website.
    The visitors are not blocked by an accessibility problem there, so the journey is not counted."""
    try:
        text = page.locator("body").inner_text(timeout=2000)
        return len(text) < 1500 and bool(BLOCK_PAGE.search(page.title() + " " + text[:600]))
    except Exception:
        return False


class SafeMode:
    """On real websites, never send anything: every request that could send data is stopped.

    A stopped request only counts as "the visitor sent the form" when the visitor has just pressed a button
    (or Enter) and the request goes to the website itself. Background requests (analytics, trackers, logs)
    are stopped too, silently: they say nothing about the visitor's journey."""

    def __init__(self):
        self.stopped = []  # form sends caused by the visitor
        self.blocked = []  # everything that was stopped, for the record
        self.armed = False  # set by the runner right before a submit-like action
        self.host = ""
        self.counts = True  # does a stopped send count as "the visitor reached the end"?

    def install(self, context):
        context.route("**/*", self._route)

    def _route(self, route):
        req = route.request
        if req.method in ("GET", "HEAD", "OPTIONS"):
            route.fallback()  # to the next check (the address guard of a hosted server), else sent as is
            return
        line = f"{req.method} {req.resource_type} {req.url[:120]}"
        self.blocked.append(line)
        if self._is_the_form(req):
            self.stopped.append(line)
        route.abort()

    def _is_the_form(self, req):
        """Only a send the visitor caused, to the website itself, in the page (not an iframe), counts."""
        if not self.armed or TRACKING.search(req.url):
            return False
        host = urlparse(req.url).hostname or ""
        if _site(host) != _site(self.host):
            return False
        if req.resource_type == "document":
            try:
                return req.frame.parent_frame is None
            except Exception:
                return False
        return req.resource_type in ("xhr", "fetch") and host == self.host  # not a chat.example.com widget
