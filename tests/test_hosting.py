"""Hosted mode: the browser may only reach public websites, one test at a time, Claude tests are limited."""

import threading
import time

import pytest

from accesstwin import hosting
from accesstwin.runner import browser

PRIVATE = ["http://localhost/", "http://localhost:8501/", "http://127.0.0.1/", "http://127.1/", "http://2130706433/",
           "http://0.0.0.0/", "http://10.0.0.5/", "http://172.16.3.4/", "http://192.168.1.1/",
           "http://169.254.169.254/latest/meta-data/", "http://100.64.0.1/", "http://[::1]/", "http://[fe80::1]/",
           "http://[fc00::1]/", "http://[::ffff:127.0.0.1]/", "http://[::ffff:169.254.169.254]/",
           "http://metadata.google.internal/", "http://printer.local/", "http://app.localhost/",
           "http://224.0.0.1/", "http://240.0.0.1/", "http://127.0.0.1:5001/"]


@pytest.mark.parametrize("url", PRIVATE)
def test_private_addresses_are_refused(url):
    assert hosting.refused(url, allow_demo=False)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/", "javascript:alert(1)",
                                 "chrome://settings", "data:text/html,hi", "http://"])
def test_only_http_and_https(url):
    assert hosting.refused(url)


def test_a_name_that_resolves_to_a_private_address_is_refused(monkeypatch):
    monkeypatch.setattr(hosting.socket, "getaddrinfo",
                        lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 80)), (2, 1, 6, "", ("10.1.2.3", 80))])
    hosting._dns.clear()
    assert hosting.refused("https://sneaky.example/")
    hosting._dns.clear()


def test_public_addresses_and_the_demo_are_allowed(monkeypatch):
    monkeypatch.setattr(hosting.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("151.101.0.144", 443))])
    hosting._dns.clear()
    assert hosting.refused("https://www.gov.uk/bank-holidays") is None
    assert hosting.refused("http://8.8.8.8/") is None
    assert hosting.refused("http://127.0.0.1:5001/broken") is None  # the built-in demo
    assert hosting.refused("http://127.0.0.1:5001/broken", allow_demo=False)
    hosting._dns.clear()


def test_off_unless_asked(monkeypatch):
    monkeypatch.delenv("ACCESSTWIN_HOSTED", raising=False)
    assert not hosting.hosted() and hosting.parallel(4) == 4 and hosting.chromium_args() == []
    monkeypatch.setenv("ACCESSTWIN_HOSTED", "1")
    assert hosting.hosted() and hosting.parallel(4) == 1
    monkeypatch.setenv("ACCESSTWIN_PARALLEL", "2")
    assert hosting.parallel(4) == 2


def test_the_browser_cannot_reach_this_machine(monkeypatch):
    """A public page that links, redirects or fetches to 127.0.0.1 gets nothing back."""
    from demo_site import brokenbank

    assert brokenbank.start_in_background()
    monkeypatch.setenv("ACCESSTWIN_HOSTED", "1")
    with browser() as b:
        context = b.new_context()
        guard = hosting.Guard(allow_demo=False)
        guard.install(context)
        page = context.new_page()
        with pytest.raises(Exception):
            page.goto("http://127.0.0.1:5001/broken", timeout=10000)
        page = context.new_page()
        page.set_content("<p>public page</p>")
        status = page.evaluate("""() => fetch('http://127.0.0.1:5001/broken').then(r => r.status, () => 'blocked')""")
        assert status == "blocked"
        context.close()
    assert len(guard.blocked) >= 2


def test_the_demo_still_opens_in_hosted_mode(monkeypatch):
    from demo_site import brokenbank

    assert brokenbank.start_in_background()
    monkeypatch.setenv("ACCESSTWIN_HOSTED", "1")
    with browser() as b:
        context = b.new_context()
        hosting.Guard().install(context)
        page = context.new_page()
        assert page.goto("http://127.0.0.1:5001/broken").ok
        context.close()


def test_one_test_at_a_time_in_order():
    turns, order, stop = hosting.Turns(), [], threading.Event()
    first, second = object(), object()
    assert turns.wait(first, stop)

    def later():
        if turns.wait(second, stop):
            order.append("second")

    t = threading.Thread(target=later)
    t.start()
    time.sleep(0.3)
    assert order == [] and turns.ahead(second) == 1
    turns.done(first)
    t.join(3)
    assert order == ["second"]
    turns.done(second)


def test_a_cancelled_wait_leaves_the_queue():
    turns, stop = hosting.Turns(), threading.Event()
    first, second = object(), object()
    turns.wait(first, stop)
    stop.set()
    assert not turns.wait(second, stop)
    assert turns.ahead(second) == 0 and list(turns.queue) == [first]


def test_claude_tests_are_limited(monkeypatch):
    monkeypatch.setenv("ACCESSTWIN_TESTS_PER_HOUR", "3")
    monkeypatch.setenv("ACCESSTWIN_TESTS_PER_DAY", "4")
    budget, me, you = hosting.Budget(), [], []
    for _ in range(3):
        assert budget.check(me) is None
        budget.spend(me)
    assert "per hour" in budget.check(me)
    assert budget.check(you) is None
    budget.spend(you)
    assert "today" in budget.check(you)
    budget.exhausted = True
    assert "used up" in budget.check([])


def test_credit_errors_are_recognised():
    assert hosting.credit_gone("Your credit balance is too low to access the Anthropic API.")
    assert not hosting.credit_gone("Overloaded")
