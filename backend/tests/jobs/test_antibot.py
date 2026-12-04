"""Siti protetti e pagine vuote senza JavaScript (spec js-formati §3), senza rete: solo testo HTML finto."""

import pytest

from searchjob.jobs import antibot

BIG = "<p>" + "Offerta di lavoro a Milano. " * 500 + "</p>"  # pagina vera oltre 10 KB


def _page(body: str, head: str = "") -> str:
    return f"<!doctype html><html><head>{head}</head><body>{body}</body></html>"


@pytest.mark.parametrize("body", [
    "Reference #18.2d351ab8.1557333295.a4e16ab",
    "<h1>Pardon Our Interruption</h1>",
    '<form id="challenge-form" action="/?__cf_chl_f_tk=abc">',
    '<span class="cf-error-code">1020</span>',
    '<script src="/cdn-cgi/challenge-platform/h/b/orchestrate/jsch/v1"></script>',
    "<script>window._pxAppId = 'PX123';</script>",
    '<script src="https://captcha.px-cdn.net/x.js"></script>',
    '<script src="https://geo.captcha-delivery.com/c.js"></script>',
    '<iframe src="/_Incapsula_Resource?CWUDNSAI=1"></iframe>',
    "Incapsula incident ID: 123",
    "Sucuri WebSite Firewall - Access Denied",
    "<script>KPSDK.scriptStart=KPSDK.now()</script>",
    '<iframe src="https://challenges.cloudflare.com/cdn-cgi/x"></iframe>',  # Crawlee blocked.py
])
def test_tier1_signatures_block_on_any_page_size(body: str) -> None:
    blocked, reason = antibot.is_blocked(200, _page(body + BIG))
    assert blocked and reason


def test_tier1_buried_under_scripts_on_big_pages() -> None:
    noise = "<script>" + "x" * 20_000 + "</script>"
    assert antibot.is_blocked(200, _page(noise + "Incapsula incident ID: 9"))[0]


@pytest.mark.parametrize("body", ["<title>Just a moment...</title>", "Checking your browser before accessing",
                                  '<div class="g-recaptcha"></div>', "<div class='h-captcha'></div>",
                                  "<h1>Access Denied</h1>", "Access to This Page Has Been Blocked",
                                  "Request unsuccessful", "blocked by security"])
def test_tier2_only_on_short_pages(body: str) -> None:
    assert antibot.is_blocked(429, _page(body))[0]
    assert not antibot.is_blocked(429, _page(body + BIG))[0]  # un articolo sulla sicurezza non è un blocco


def test_tier2_length_is_measured_without_scripts() -> None:
    shell = _page("<title>Just a moment...</title><script>" + "x" * 20_000 + "</script>")
    assert antibot.is_blocked(200, shell)[0]  # pagina corta sotto 20 KB di script


@pytest.mark.parametrize("widget", ['<div class="g-recaptcha"></div>', "<div class='h-captcha'></div>"])
def test_captcha_form_on_a_working_page_is_not_a_block(widget: str) -> None:
    assert antibot.is_blocked(200, _page(f"<form>{widget}<button>Invia</button></form>")) == (False, "")


def test_cloudflare_challenge_header() -> None:
    blocked, reason = antibot.is_blocked(200, _page(BIG), {"cf-mitigated": "challenge"})
    assert blocked and "Cloudflare" in reason
    assert not antibot.is_blocked(200, _page(BIG), {"cf-mitigated": "altro"})[0]


def test_forbidden_with_html_body_is_blocked() -> None:
    blocked, reason = antibot.is_blocked(403, _page("<p>Non disponibile</p>"))
    assert blocked and "403" in reason


@pytest.mark.parametrize(("status", "body"), [(403, ""), (503, "   "), (403, '{"errore": "vietato"}'),
                                              (429, _page("<p>Troppe richieste</p>")),  # temporaneo, senza firma
                                              (503, _page("<p>In manutenzione</p>")),
                                              (404, _page("<p>Pagina non trovata</p>")),
                                              (500, _page("<p>Errore</p>")), (200, _page(BIG))])
def test_not_blocked(status: int, body: str) -> None:
    assert antibot.is_blocked(status, body) == (False, "")


def test_waf_presence_is_only_a_hint() -> None:
    headers = {"set-cookie": "incap_ses_123=abc; path=/", "cf-ray": "8a-MXP"}
    assert antibot.is_blocked(200, _page(BIG), headers) == (False, "")
    hint = antibot.waf_hint(headers)
    assert "Incapsula" in hint and "Cloudflare" in hint
    assert antibot.waf_hint({"x-sucuri-id": "1"}) == "Sucuri"
    assert antibot.waf_hint({"set-cookie": "visid_incap_9=x"}) == "Incapsula"
    assert antibot.waf_hint({}) == "" and antibot.waf_hint(None) == ""


@pytest.mark.parametrize("html", [
    _page('<div id="root"></div><script src="/app.js"></script>'),
    _page('<div id="__next"> </div>'),
    _page('<div id="___gatsby"></div>'),
    _page("<app-root></app-root>"),
    _page('<noscript>You need to enable JavaScript to run this app.</noscript><div id="main"></div>'),
    _page("<noscript>Per favore abilita JavaScript</noscript>"),
    _page("<p>Ciao</p><script>" + "var a=1;" * 200 + "</script>"),
    _page('<script id="__NEXT_DATA__" type="application/json">{}</script>'),
    _page('<script>window.__NUXT__={}</script>'),
    _page('<script src="/_nuxt/entry.js"></script>'),
    _page('<div ng-version="17.0.0"></div>'),
    _page("<script>window.__remixContext = {}</script>"),
    _page("<astro-island></astro-island>"),
    _page('<script id="__APOLLO_STATE__">{}</script>'),
    _page('<body data-sveltekit-preload-data="hover"></body>'),
])
def test_needs_js_signals(html: str) -> None:
    assert antibot.needs_js(html)


@pytest.mark.parametrize("html", [_page("<p>Ciao</p><script>var a=1;</script>"), _page('<div id="root"><p>x</p></div>'),
                                  _page("<noscript><img src='/pixel.gif'></noscript>"), "", _page(BIG)])
def test_needs_js_no_signal(html: str) -> None:
    assert antibot.needs_js(html) is None
