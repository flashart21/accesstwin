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


def test_scrolling_down_a_long_page_is_normal():
    from accesstwin.runner import Step, _going_in_circles
    assert not _going_in_circles([Step(i, "", "scroll_down", "") for i in range(1, 7)])


def test_waits_for_splash_screen(browser):
    from accesstwin.site import settle
    page = browser.new_page()
    page.set_content("<body><div id=l>Loading</div><script>setTimeout(() => document.body.innerHTML ="
                     " '<h1>Admissions</h1><p>' + 'How to apply as a student. '.repeat(5) + '</p>', 1500)</script>")
    settle(page)
    assert "Admissions" in page.inner_text("body")
    page.close()


def test_chat_widget_on_a_subdomain_is_not_the_form():
    from accesstwin.site import SafeMode
    safe = SafeMode()
    safe.host, safe.armed = "www.canada.ca", True
    req = type("R", (), {"url": "https://service1.chat.canada.ca/getWidgetCfg.php", "resource_type": "xhr"})()
    assert not safe._is_the_form(req)
    req.url = "https://www.canada.ca/api/apply"
    assert safe._is_the_form(req)


def test_reliability_rules():
    from accesstwin.brain import evidence_on_page
    from accesstwin.runner import is_submit_task
    assert evidence_on_page("It costs  £94.50 to renew", "Online: it costs £94.50 to renew your passport.")
    assert not evidence_on_page("It costs £50 to renew", "Online: it costs £94.50 to renew your passport.")
    assert is_submit_task("Create an account") and is_submit_task("Send a message with the contact form")
    assert not is_submit_task("Find how to apply for a passport")


def test_evidence_tolerates_formatting_but_not_inventions():
    from accesstwin.brain import evidence_on_page

    page = "Bank holidays\nThe next bank holiday in England and Wales is\n25 December\nChristmas Day"
    assert evidence_on_page("The next bank holiday in England and Wales is 25 December", page)  # line breaks
    assert evidence_on_page("\u201cThe next bank holiday\u201d \u2026 25 December Christmas Day", page)  # quotes, cut
    assert evidence_on_page("Bank holidays: the next bank holiday in England and Wales is 25 December.", page)
    assert evidence_on_page("the next bank holiday in England and Wales is 25 December, Boxing Day", page)  # edge
    assert not evidence_on_page("The next bank holiday in England and Wales is 26 December", page)  # wrong date
    assert not evidence_on_page("Passports cost 102 pounds when you renew online", page)  # invented


def test_captcha_without_audio_is_found(browser):
    from accesstwin import audit
    page = browser.new_page()
    page.set_content('<form><img src="/captcha.png" alt="Image CAPTCHA" width=120 height=40>'
                     '<input aria-label="Code"></form>')
    assert any(i.rule == "captcha-no-alternative" for i in audit.own_checks(page))
    page.set_content('<form><img src="/captcha.png" alt="Image CAPTCHA" width=120 height=40>'
                     '<button>Play audio code</button></form>')
    assert not any(i.rule == "captcha-no-alternative" for i in audit.own_checks(page))
    page.close()


def test_karim_tremor_follows_the_wcag_target_size():
    from accesstwin.page_tools import Element
    from accesstwin.personas import Karim

    def hits(size, seed):
        el = Element(1, "input", "checkbox", "", True, False, 100, 100, size, size, 16, 21, True)
        x, y = Karim(seed=seed).click_point(el)
        return el.x <= x <= el.x + el.w and el.y <= y <= el.y + el.h

    assert all(hits(24, s) for s in range(300))  # WCAG 2.5.8 minimum size: always hit
    assert not any(hits(9, s) for s in range(300))  # the BrokenBank checkbox: never hit


def test_a_network_hiccup_is_retried():
    from accesstwin.site import open_page

    class FlakyPage:
        calls = 0

        def goto(self, url, timeout=0):
            self.calls += 1
            if self.calls < 3:
                raise RuntimeError("Page.goto: net::ERR_NAME_NOT_RESOLVED at " + url)
            return "ok"

        def wait_for_timeout(self, ms):
            pass

    page = FlakyPage()
    assert open_page(page, "https://www.example.org") == "ok" and page.calls == 3
    page = FlakyPage()
    try:
        open_page(page, "http://127.0.0.1:5001")  # the local demo is not running: say so at once
        raise AssertionError("expected an error")
    except RuntimeError:
        assert page.calls == 1


def test_cookie_banner_is_refused_rather_than_accepted(browser):
    from accesstwin.site import dismiss_cookies
    page = browser.new_page()
    page.set_content('<div id=b><button onclick="document.title=\'accepted\'">Accept additional cookies</button>'
                     '<button onclick="document.title=\'rejected\'">Reject additional cookies</button></div>')
    assert dismiss_cookies(page) and page.title() == "rejected"
    page.close()


def test_a_click_on_something_covering_the_target_is_a_miss(browser):
    from accesstwin.personas import Persona
    page = browser.new_page(viewport={"width": 800, "height": 600})
    page.set_content('<body style="margin:0">'
                     '<label for=c data-at-id=1 style="position:absolute;left:0;top:0;width:200px;height:40px">'
                     'I accept</label><input type=checkbox id=c data-at-id=2 style="position:absolute;left:210px;top:10px">'
                     '<a href="#y" data-at-id=3 style="position:absolute;left:0;top:450px;width:200px;height:40px">'
                     'Passport fees</a>'
                     '<div style="position:fixed;left:0;right:0;bottom:0;height:200px;background:#eee">Cookies</div>')
    assert Persona._landed_on(page, 2, 215, 15) == "hit"  # on the checkbox
    assert Persona._landed_on(page, 2, 50, 20) == "hit"  # on its label: it ticks the box too
    where = Persona._landed_on(page, 3, 50, 470)  # the link is under a cookie banner
    assert where != "hit" and "Cookies" in where
    assert Persona._landed_on(page, 2, 500, 100) == "an empty part of the page"
    page.close()


def test_jumping_to_different_places_is_not_going_in_circles():
    from accesstwin.personas import Action
    from accesstwin.runner import Step, _going_in_circles, describe

    targets = ["textbox: Name", "button: submit", "textbox: Email", "radio: Central Park"]
    steps = [Step(i, "", describe(Action("jump_to", text=t)), "") for i, t in enumerate(targets)]
    assert not _going_in_circles(steps)
    steps = [Step(i, "", describe(Action("jump_to", text="button: submit")), "") for i in range(4)]
    assert _going_in_circles(steps)


def test_a_covered_target_is_reported_as_covered_not_as_a_miss(browser):
    from accesstwin import page_tools
    from accesstwin.personas import Action, Lina
    page = browser.new_page(viewport={"width": 800, "height": 600})
    page.set_content('<a href="#go" style="position:absolute;left:10px;top:400px;padding:10px">Get a passport</a>'
                     '<div style="position:fixed;left:0;right:0;bottom:0;height:300px;background:#fff">'
                     'Help us improve this site</div>')
    els = {e.text: e for e in page_tools.list_elements(page)}
    lina = Lina()
    outcome = lina.execute(page, Action("click", els["Get a passport"].id),
                           type("P", (), {"elements": {e.id: e for e in els.values()}})())
    assert "is on top of it" in outcome and "missed" not in outcome
    page.close()


def test_fatima_chooses_in_a_drop_down_list_with_the_arrows(browser):
    from accesstwin.personas import Action, Fatima
    page = browser.new_page()
    page.set_content('<label>City <select><option>Pick one</option><optgroup label="R"><option>Rabat</option>'
                     '</optgroup><optgroup label="T"><option>Toronto</option></optgroup></select></label>')
    f = Fatima()
    f.jump_to(page, "combobox: City")
    assert 'current choice: "Rabat"' in f._execute(page, Action("press_down"))
    assert 'current choice: "Toronto"' in f._execute(page, Action("press_down"))
    assert 'current choice: "Rabat"' in f._execute(page, Action("press_up"))
    page.close()


def test_a_form_sent_after_typing_into_an_unnamed_field_is_not_a_success():
    from accesstwin.runner import Step, _confirm_sent
    named = [Step(1, "", 'type "a@b.c"', 'you typed "a@b.c" into: - textbox "eMail Address:": a@b.c')]
    blind = [Step(1, "", 'type "a@b.c"', 'you typed "a@b.c" into: - textbox: a@b.c')]
    assert _confirm_sent("Send the survey", named, "claude")[0]
    assert not _confirm_sent("Send the survey", blind, "claude")[0]


def test_rate_limit_and_firewall_pages_are_not_counted(browser):
    from accesstwin.site import refused_by_site
    page = browser.new_page()
    for text in ("<title>Request Rejected</title>The requested URL was rejected.",
                 "<h1>Too Many Requests</h1>You are being blocked for too many requests."):
        page.set_content(text)
        assert refused_by_site(page)
    page.set_content("<h1>Renew a driver's licence</h1><p>You can renew online.</p>")
    assert not refused_by_site(page)
    page.close()


def test_visitors_never_solve_a_captcha(browser):
    from accesstwin import page_tools
    from accesstwin.personas import Action, Perception
    from accesstwin.runner import _at_captcha, _is_captcha_field
    page = browser.new_page()
    page.set_content('<form><label for=n>Name</label><input id=n>'
                     '<img src="/image_captcha?sid=1" alt="Image CAPTCHA" width=180 height=60>'
                     '<label for=c>Quel code est dissimulé dans l\'image ?</label><input id=c name=captcha_response>'
                     '</form>')
    els = {e.id: e for e in page_tools.list_elements(page)}
    p = Perception("", elements=els)
    name = next(e for e in els.values() if e.tag == "input" and page.locator(f'[data-at-id="{e.id}"]').get_attribute("id") == "n")
    code = next(e for e in els.values() if e.tag == "input" and page.locator(f'[data-at-id="{e.id}"]').get_attribute("id") == "c")
    assert not _is_captcha_field(page, Action("type_text", name.id, "Karim"), p)
    assert _is_captcha_field(page, Action("type_text", code.id, "6B5SE"), p)
    assert _at_captcha(page, "fatima")[0] == "blocked"  # image only: a barrier for her
    assert _at_captcha(page, "karim")[0] == "success"  # he could read it: end of the form, not solved
    from accesstwin.runner import _empty_captcha
    assert _empty_captcha(page)  # a form sent now would go without its CAPTCHA
    page.fill("#c", "x")
    assert not _empty_captcha(page)
    page.close()
