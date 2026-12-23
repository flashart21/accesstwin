"""Running AccessTwin as a public website (for example on Streamlit Community Cloud).

Everything here is off unless the setting ACCESSTWIN_HOSTED=1 is present, so a local install behaves as before.
In hosted mode:
- one test runs at a time on the whole server, the others wait their turn in order;
- each test has a time limit, and a test whose page was closed is stopped;
- tests that use Claude are limited per visitor and per day, to protect the API credit;
- the browsers may only reach public web addresses: never this machine, a private network or a cloud
  metadata service, checked after name resolution, on redirects and on every request the page makes."""

import collections
import datetime
import ipaddress
import os
import socket
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

DEMO_PORT = 5001  # the built-in BrokenBank demo: the only local address a hosted test may open


def setting(name, default=""):
    value = os.getenv(name)
    return default if value is None or value == "" else value


def hosted():
    return setting("ACCESSTWIN_HOSTED").strip().lower() in ("1", "true", "yes", "on")


def number(name, default):
    try:
        return int(setting(name, str(default)))
    except ValueError:
        return default


def parallel(n_visitors):
    """How many browsers run side by side: all of them locally, one by default when hosted (memory)."""
    if not hosted():
        return n_visitors
    return max(1, min(n_visitors, number("ACCESSTWIN_PARALLEL", 1)))


def idle_seconds():
    """A test whose page has not asked for news for this long is taken as abandoned (tab closed)."""
    return number("ACCESSTWIN_IDLE_SECONDS", 90)


def test_seconds():
    return number("ACCESSTWIN_TEST_SECONDS", 420)


def chromium_path():
    """A Chromium given in the settings, else the system one a hosted server installs (packages.txt)."""
    path = setting("ACCESSTWIN_CHROMIUM")
    if path == "playwright":  # the one downloaded by `playwright install chromium`
        return ""
    if path:
        return path
    if hosted():
        for candidate in ("/usr/bin/chromium", "/usr/bin/chromium-browser"):
            if Path(candidate).exists():
                return candidate
    return ""


def chromium_args():
    if not hosted():
        return []
    return ["--disable-dev-shm-usage", "--disable-gpu", "--disable-extensions", "--no-first-run",
            "--mute-audio", "--disable-background-networking", "--disable-component-update",
            "--renderer-process-limit=2"]


# ------------------------------------------------------------------------------------------- address safety
REFUSED = "This address cannot be tested here: only public websites can be opened from this server."


def _bad_ip(ip):
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast


_dns = {}  # host -> (time, refused?)


def refused(url, allow_demo=True):
    """None when the browser may open this address, else a sentence saying why not."""
    try:
        p = urlparse(url)
        port = p.port
    except ValueError:
        return "This is not a valid web address."
    if p.scheme not in ("http", "https"):
        return "Only web addresses that start with http or https can be tested."
    host = (p.hostname or "").rstrip(".").lower()
    if not host:
        return "This is not a valid web address."
    if allow_demo and host in ("127.0.0.1", "localhost") and port == DEMO_PORT:
        return None
    try:  # an address written as numbers
        return REFUSED if _bad_ip(ipaddress.ip_address(host)) else None
    except ValueError:
        pass
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
        return REFUSED
    now = time.time()
    seen = _dns.get(host)
    if seen and now - seen[0] < 60:
        return REFUSED if seen[1] else None
    try:
        infos = socket.getaddrinfo(host, port or (443 if p.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return None  # the browser will say the address does not exist
    bad = any(_bad_ip(ipaddress.ip_address(info[4][0].split("%")[0])) for info in infos)
    _dns[host] = (now, bad)
    return REFUSED if bad else None


READABLE = ("document", "xhr", "fetch", "eventsource")


class Guard:
    """Installed on a browser context in hosted mode. Every request is checked; requests whose answer the
    page can read are fetched here without following redirects, so each redirect is checked too."""

    def __init__(self, allow_demo=True):
        self.allow_demo = allow_demo
        self.blocked = []

    def install(self, context):
        context.route("**/*", self._route)
        try:
            context.route_web_socket("**/*", self._socket)
        except AttributeError:  # an older Playwright: web sockets are not checked
            pass

    def _socket(self, ws):
        if refused(ws.url.replace("ws", "http", 1), self.allow_demo):
            self.blocked.append(ws.url[:120])
            ws.close()
        else:
            ws.connect_to_server()

    def _route(self, route):
        req = route.request
        if refused(req.url, self.allow_demo):
            self.blocked.append(req.url[:120])
            route.abort("blockedbyclient")
            return
        if req.resource_type not in READABLE or req.url.startswith(f"http://127.0.0.1:{DEMO_PORT}"):
            route.fallback()
            return
        try:
            response = route.fetch(max_redirects=0)
        except Exception:
            route.fallback()  # let the browser report its own network error
            return
        if 300 <= response.status < 400:
            target = response.headers.get("location", "")
            if target:
                from urllib.parse import urljoin

                if refused(urljoin(req.url, target), self.allow_demo):
                    self.blocked.append(target[:120])
                    route.abort("blockedbyclient")
                    return
        route.fulfill(response=response)


# ------------------------------------------------------------------------------------------- one test at a time
class Turns:
    """A first-come, first-served queue for the whole server."""

    def __init__(self):
        self.cv = threading.Condition()
        self.queue = collections.deque()

    def wait(self, ticket, stop):
        with self.cv:
            self.queue.append(ticket)
            while self.queue[0] is not ticket:
                if stop.is_set():
                    self.queue.remove(ticket)
                    self.cv.notify_all()
                    return False
                self.cv.wait(0.5)
            return True

    def done(self, ticket):
        with self.cv:
            if ticket in self.queue:
                self.queue.remove(ticket)
            self.cv.notify_all()

    def ahead(self, ticket):
        with self.cv:
            return list(self.queue).index(ticket) if ticket in self.queue else 0


TURNS = Turns()


# ------------------------------------------------------------------------------------------- limits on Claude
class Budget:
    """Tests that use Claude: a few per visitor per hour, and a cap for the whole server per day."""

    def __init__(self):
        self.lock = threading.Lock()
        self.day, self.used = None, 0
        self.exhausted = False  # set when the API says the credit is used up

    def per_hour(self):
        return number("ACCESSTWIN_TESTS_PER_HOUR", 3)

    def per_day(self):
        return number("ACCESSTWIN_TESTS_PER_DAY", 60)

    def check(self, history):
        """None when one more Claude test is allowed, else the sentence to show. `history`: this visitor's
        recent test times."""
        if self.exhausted:
            return "The Claude credit for this public demo is used up."
        recent = [t for t in history if time.time() - t < 3600]
        if len(recent) >= self.per_hour():
            minutes = int((3600 - (time.time() - min(recent))) // 60) + 1
            return f"Tests with Claude are limited to {self.per_hour()} per hour for each visitor. Try again in {minutes} min."
        with self.lock:
            if self.day != datetime.date.today():
                self.day, self.used = datetime.date.today(), 0
            if self.used >= self.per_day():
                return "The public demo has reached its number of tests with Claude for today."
        return None

    def spend(self, history):
        history.append(time.time())
        with self.lock:
            if self.day != datetime.date.today():
                self.day, self.used = datetime.date.today(), 0
            self.used += 1


BUDGET = Budget()


def credit_gone(text):
    text = text.lower()
    return "credit balance" in text or "billing" in text or "spend limit" in text or "usage limit" in text


# ------------------------------------------------------------------------------------------- browser on a server
_browser_ready = threading.Lock()


def _launches():
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            path = chromium_path()
            p.chromium.launch(args=chromium_args(), **({"executable_path": path} if path else {})).close()
        return True
    except Exception:
        return False


def ensure_browser():
    """Hosted: use the system Chromium (packages.txt) when Playwright can drive it, else download Playwright's
    own once. Returns a sentence when no browser could be made ready, else None."""
    if not hosted():
        return None
    with _browser_ready:
        if _launches():
            return None
        os.environ["ACCESSTWIN_CHROMIUM"] = "playwright"  # stop trying the system one
        import subprocess
        import sys

        try:
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True,
                           timeout=600)
        except Exception:
            pass
        return None if _launches() else "The browser could not start on this server."
