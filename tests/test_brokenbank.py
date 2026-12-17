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


def test_safe_mode_stops_the_form_and_counts_it_as_reached(site, browser):
    v = runner.run_visit(browser, site + "/fixed", "Create an account", "fatima", brain="offline",
                         success_text="", safe=True)
    assert v.status == "success", v.reason
    assert "safe mode" in v.reason


def test_rotor_cannot_find_an_unnamed_button(site, browser):
    from accesstwin.personas import Fatima

    page = browser.new_page()
    page.goto(site + "/broken")
    assert "no button" in Fatima.jump_to(page, "button: Continue")
    page.goto(site + "/fixed")
    assert "Create my account" in Fatima.jump_to(page, "button: Create my account")
    page.close()


def test_replay_gif(site, browser, tmp_path):
    from PIL import Image
    from accesstwin import replay
    v = visit(browser, site + "/broken", "karim")
    data = replay.make_gif(v, "Create an account", tmp_path / "karim.gif")
    assert data[:6] == b"GIF89a"
    assert Image.open(tmp_path / "karim.gif").n_frames == len(v.steps) + 1


def test_html_report(site, browser):
    from accesstwin import html_report
    visits = [visit(browser, site + "/broken", k) for k in ("karim", "lina")]
    page = html_report.as_html(site + "/broken", {"Create an account": visits})
    assert page.startswith("<!DOCTYPE html>") and "0 / 2" in page
    assert page.count("data:image/gif;base64,") == 2


def test_cli_min_score(site, tmp_path):
    import subprocess
    import sys

    def cli(*args):
        return subprocess.run([sys.executable, "-m", "accesstwin", *args, "--task", "Create an account",
                               "--success", "Welcome", "--offline", "--visitors", "karim"],
                              capture_output=True, text=True).returncode

    assert cli(site + "/fixed", "--min-score", "1", "--html", str(tmp_path / "r.html")) == 0
    assert (tmp_path / "r.html").exists()
    assert cli(site + "/broken", "--min-score", "0.5") == 1


def test_safe_mode_ignores_background_requests(site, browser):
    from accesstwin.site import SafeMode
    context = browser.new_context()
    safe = SafeMode()
    safe.host = "127.0.0.1"
    safe.install(context)
    page = context.new_page()
    page.goto(site + "/fixed")
    post = "url => fetch(url, {method: 'POST', body: 'x'}).catch(() => 0)"
    page.evaluate(post, site + "/api/save")  # not after a button press: background
    safe.armed = True
    page.evaluate(post, site + "/analytics/collect")  # tracker, even right after a press
    page.evaluate(post, "https://example.org/api/save")  # another website
    assert safe.stopped == [] and len(safe.blocked) == 3
    safe.armed = False
    page.evaluate("""url => { const f = document.createElement('form'); f.method = 'post'; f.action = url;
        document.body.append(f); f.submit(); }""", site + "/background")  # no button pressed
    page.wait_for_timeout(300)
    assert safe.stopped == []
    page.goto(site + "/fixed")
    safe.armed = True
    page.evaluate("""url => { const f = document.createElement('iframe'); document.body.append(f);
        f.contentDocument.body.innerHTML = '<form method=post action="' + url + '"></form>';
        f.contentDocument.forms[0].submit(); }""", site + "/widget")  # a form inside an iframe
    page.wait_for_timeout(300)
    assert safe.stopped == []
    page.evaluate(post, site + "/api/save")  # the visitor pressed a button: this is the form
    assert len(safe.stopped) == 1
    context.close()


def test_bot_wall_is_not_counted(browser):
    from accesstwin.site import refused_by_site
    page = browser.new_page()
    page.set_content("<title>Access Denied</title><h1>Access Denied</h1>"
                     "<p>You don't have permission to access this server. Reference #18.5a</p>")
    assert refused_by_site(page)
    page.set_content("<h1>Welcome</h1><p>Pay your parking ticket online.</p>")
    assert not refused_by_site(page)
    page.close()
    assert report.score([type("V", (), {"status": s})() for s in ("success", "refused", "blocked")]) == (1, 2)


def test_element_ids_stay_unique(browser):
    from accesstwin import page_tools
    page = browser.new_page()
    page.set_content("<button>A</button><button>B</button>")
    page_tools.list_elements(page)
    page.evaluate("document.body.append(document.querySelector('button').cloneNode(true))")  # a carousel copies a slide
    page_tools.list_elements(page)
    ids = page.evaluate("[...document.querySelectorAll('[data-at-id]')].map(e => e.dataset.atId)")
    assert len(ids) == len(set(ids)) == 3
    page.close()


def test_visitors_stop_going_in_circles():
    from accesstwin.runner import Step, _going_in_circles
    steps = lambda *acts: [Step(i, "", a, "") for i, a in enumerate(acts, 1)]
    assert _going_in_circles(steps("click [15]", "click [15]", "click [15]", "click [15]"))
    assert not _going_in_circles(steps("press_tab", "press_tab", "press_tab", "press_tab"))
    assert _going_in_circles(steps(*["scroll_down", "scroll_up"] * 5))
    assert not _going_in_circles(steps("click [3]", "scroll_down", "click [3]", "scroll_down"))


def test_click_in_text_box_says_how_to_type(site, browser):
    from accesstwin.personas import Persona
    page = browser.new_page()
    page.goto(site + "/fixed")
    page.click("input")
    assert "type_text" in Persona._focus_note(page, 3)
    page.close()
