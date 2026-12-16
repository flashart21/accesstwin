"""End-to-end check with the offline visitors: the broken site blocks everyone, the fixed one blocks no one."""

import threading

import pytest
from werkzeug.serving import make_server

from accesstwin import report, runner
from demo_site.brokenbank import create_app


@pytest.fixture(scope="module")
def site():
    server = make_server("127.0.0.1", 0, create_app())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with runner.browser() as b:
        yield b


def visit(browser, url, key):
    return runner.run_visit(browser, url, "Create an account", key, brain="offline", success_text="Welcome")


EXPECTED_RULE = {"fatima": "keyboard-unreachable", "jean": "pale-text", "karim": "small-target", "lina": "cryptic-error"}


@pytest.mark.parametrize("key", ["fatima", "jean", "karim", "lina"])
def test_each_visitor_is_blocked_by_their_trap(site, browser, key):
    v = visit(browser, site + "/broken", key)
    assert v.status == "blocked", v.reason
    rules = [issue.rule for issue, _ in report.main_issues(v)]
    assert EXPECTED_RULE[key] in rules


@pytest.mark.parametrize("key", ["fatima", "jean", "karim", "lina"])
def test_everyone_succeeds_on_fixed_site(site, browser, key):
    v = visit(browser, site + "/fixed", key)
    assert v.status == "success", v.reason


def test_fixed_site_has_no_own_issues(site, browser):
    from accesstwin import audit

    page = browser.new_page()
    page.goto(site + "/fixed")
    assert [i.rule for i in audit.own_checks(page)] == []
    page.close()
