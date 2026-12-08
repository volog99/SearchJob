"""Rilevamento dei CAPTCHA nel modulo (spec dell'invio automatico §6.2): solo rilevare. Ogni riconoscitore ha il suo
falso positivo realistico. Pagine finte in Chromium; ogni richiesta esterna è servita vuota (nessun sito reale)."""

from collections.abc import Iterator
from typing import Any

import pytest

from searchjob.applications.forms import captcha
from searchjob.applications.forms.agent import _blocker

BADGE = "https://www.google.com/recaptcha/api2/anchor?ar=1&k=6Lc_finta&co=aHR0cHM6&hl=it&v=x&size=invisible&cb=1"


@pytest.mark.parametrize(("url", "passive"), [
    (BADGE, True),
    ("https://www.recaptcha.net/recaptcha/enterprise/anchor?k=6Lc_finta&size=invisible", True),
    ("https://www.google.com/recaptcha/api2/anchor?ar=1&k=6Lc_finta&size=normal", False),  # casella «non sono un robot»
    ("https://www.google.com/recaptcha/api2/bframe?k=6Lc_finta", False),  # la sfida aperta conta sempre
    ("https://ditta.it/recaptcha/anchor?size=invisible", False),  # non è Google
    ("", False),
])
def test_passive_recaptcha_badge(url: str, passive: bool) -> None:
    assert captcha.is_passive_recaptcha_badge(url) is passive


@pytest.fixture()
def page(browser: Any) -> Iterator[Any]:
    p = browser.new_page()
    p.route("**/*", lambda route: route.fulfill(status=200, body="", content_type="text/html"))
    yield p
    p.close()


def _load(page: Any, body: str, title: str = "Candidati") -> Any:
    page.set_content(f"<!doctype html><html><head><title>{title}</title></head><body><form>"
                     f"<label>Nome <input name='nome'></label>{body}<button>Invia</button></form></body></html>")
    return page


@pytest.mark.browser
@pytest.mark.parametrize(("body", "title", "kind"), [
    ('<div class="h-captcha" data-sitekey="k-finta"></div>', "Candidati", "hcaptcha"),
    # hCaptcha usa anche data-sitekey: va riconosciuto prima di reCAPTCHA
    ('<script src="https://hcaptcha.com/1/api.js"></script><div data-sitekey="k-finta"></div>', "Candidati",
     "hcaptcha"),
    ('<div class="cf-turnstile" data-sitekey="k-finta"></div>', "Candidati", "turnstile"),
    ('<script src="https://challenges.cloudflare.com/turnstile/v0/api.js"></script>', "Candidati", "turnstile"),
    ('<div id="challenge-stage"></div><p>Verifying you are human. This may take a few seconds.</p>',
     "Just a moment...", "cloudflare"),
    ("<p>Attendere prego</p>", "Solo un momento...", "cloudflare"),
    ('<div class="g-recaptcha" data-sitekey="k-finta"></div>', "Candidati", "recaptcha_v2"),
    ('<iframe src="https://www.google.com/recaptcha/api2/bframe?k=x" width="400" height="580"></iframe>',
     "Candidati", "riquadro"),
    ('<iframe src="https://geo.captcha-delivery.com/captcha/?initialCid=x" width="400" height="500"></iframe>',
     "Candidati", "riquadro"),  # DataDome
    ("<p>Spunta la casella: non sono un robot</p>", "Candidati", "testo"),
])
def test_challenge_is_detected_and_stops_the_form(page: Any, body: str, title: str, kind: str) -> None:
    _load(page, body, title)
    assert captcha.detect(page) == kind
    assert "CAPTCHA" in (_blocker(page) or "")


@pytest.mark.browser
@pytest.mark.parametrize("body", [
    # badge passivo di reCAPTCHA invisibile: c'è su ogni pagina, non è una sfida
    f'<div style="position:fixed;bottom:14px;right:0"><iframe title="reCAPTCHA" src="{BADGE}" width="256" '
    'height="60"></iframe></div>',
    # finestra della sfida già caricata ma nascosta (reCAPTCHA invisibile la tiene pronta fuori dalla pagina)
    '<div style="visibility:hidden;position:absolute;top:-10000px"><iframe src="https://www.google.com/recaptcha/'
    'api2/bframe?k=x" width="400" height="580"></iframe></div>',
    # riquadro di sfida precaricato piccolo (1×1): cresce solo quando chiede qualcosa
    '<iframe src="https://challenges.cloudflare.com/cdn-cgi/finto" width="1" height="1"></iframe>',
    '<script src="https://www.google.com/recaptcha/api.js?render=explicit"></script>',  # nessun widget
    # reCAPTCHA v3 e le versioni invisibili non chiedono nulla: si invia, l'esito dirà se il sito ha rifiutato
    '<script src="https://www.google.com/recaptcha/api.js?render=6Lc_finta"></script>',
    '<div class="g-recaptcha" data-sitekey="k-finta" data-size="invisible"></div>',
    '<script src="https://www.google.com/recaptcha/api.js"></script><button class="g-recaptcha" '
    'data-sitekey="k-finta" data-callback="invia" data-action="submit">Conferma</button>',
    '<script src="https://hcaptcha.com/1/api.js"></script><div class="h-captcha" data-sitekey="k-finta" '
    'data-size="invisible"></div>',
    '<div data-sitekey="k-finta"></div>',  # chiave di un altro servizio, senza script di hCaptcha o reCAPTCHA
    "<p>Questo sito è protetto da reCAPTCHA e si applicano le Norme sulla privacy e i Termini di servizio di "
    "Google.</p>",
    "<p>This site is protected by reCAPTCHA and the Google Privacy Policy and Terms of Service apply.</p>",
    # gestione bot di Cloudflare su una pagina normale: non è il controllo «Just a moment»
    '<script src="/cdn-cgi/challenge-platform/scripts/jsd/main.js"></script>',
    "<p>Un momento: carica il CV in PDF prima di inviare.</p>",
    '<iframe src="https://www.youtube-nocookie.com/embed/finto" width="400" height="300"></iframe>',
    "",
])
def test_false_positives_do_not_stop_the_form(page: Any, body: str) -> None:
    _load(page, body)
    assert captcha.detect(page) is None
    assert _blocker(page) is None
