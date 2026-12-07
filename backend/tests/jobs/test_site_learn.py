"""«Impara un sito» (F56): contratto con un sito finto locale che chiede l'accesso, senza rete vera e senza token.
Il browser è un guidatore finto (`FakeDriver`): accede con una richiesta HTTP al sito finto, come farebbe l'utente."""

import http.server
import json
import logging
import threading
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from pydantic import ValidationError
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core import redact
from searchjob.core.db import engine
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs import site_learn_run, site_session, webpolicy
from searchjob.jobs import site_learning as sl
from searchjob.jobs.limits import update_limits
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.recipe import Recipe
from searchjob.jobs.site_learn_run import PageState
from searchjob.jobs.sources import SearchQuery, fetch_source, jsonld
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from tests.fakes.fake_provider import FakeProvider

SID = "sessione-segreta-0123456789"
LIST = ("<html><body><a href='/logout'>Esci</a>"
        + "".join(f"<div class='job-card'><h2><a href='/j/{i}'>Posto {i}</a></h2></div>" for i in range(1, 5))
        + "</body></html>")
LOGIN = "<html><body><form><input type='password' name='p'></form></body></html>"
# Pagina dopo l'accesso con i dati di una persona terza (finti): referente ed email non arrivano mai al cloud
PEOPLE = LIST.replace("</body>", "<p>Referente: Anna Bianchi, scrivi a anna.bianchi@ditta-finta.it</p></body>")


class _Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        return

    def _send(self, body: str, status: int = 200, headers: dict[str, str] | None = None) -> None:
        data = body.encode()
        self.send_response(status)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self._send("ok", headers={"Set-Cookie": f"sid={SID}; Path=/"})

    def do_GET(self) -> None:
        if self.path == "/robots.txt":
            return self._send("User-agent: *\nDisallow: /\n")  # solo informazione: non blocca
        if self.path.startswith("/pubblico"):
            return self._send(LIST)
        if self.path.startswith("/login"):
            return self._send(LOGIN)
        if self.path.startswith("/persone"):
            return self._send(PEOPLE if f"sid={SID}" in (self.headers.get("Cookie") or "") else LOGIN)
        self._send(LIST if f"sid={SID}" in (self.headers.get("Cookie") or "") else LOGIN)


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Site)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class FakeDriver:
    """Finestra finta: dopo `after` controlli l'utente ha accesso (e prima, se serve, risolto un CAPTCHA)."""
    made: list[FakeDriver] = []

    def __init__(self, base: str, *, after: int = 2, captcha: int = 0) -> None:
        self.base, self.after, self.captcha, self.n, self.closed = base, after, captcha, 0, False
        self.jar = httpx.Client()
        self.url = ""
        FakeDriver.made.append(self)

    def open(self, url: str) -> None:
        self.url = url

    def state(self) -> PageState:
        self.n += 1
        if self.n <= self.captcha:
            return PageState(self.url, True, True)
        if self.n >= self.after:
            if not self.jar.cookies:
                self.jar.post(f"{self.base}/login", data={"u": "x"})
            return PageState(f"{self.base}/lavora", False, False)
        return PageState(self.url, True, False)

    def cookies(self) -> list[dict[str, Any]]:
        return [{"name": c.name, "value": c.value, "domain": c.domain, "path": c.path}
                for c in self.jar.cookies.jar]

    def close(self) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def quiet(monkeypatch: pytest.MonkeyPatch, db: Session) -> Iterator[None]:
    monkeypatch.setattr(webpolicy, "private", lambda url: False)  # il sito finto è su 127.0.0.1
    monkeypatch.setattr(jsonld.limiter, "wait", lambda url: None)
    FakeDriver.made.clear()
    vault.reset()  # cassaforte nuova e aperta: non dipende da ciò che hanno lasciato altri file nello stesso processo
    vault.setup("password-test")
    yield
    redact.forget_all()


@pytest.fixture
def profile(db: Session) -> Iterator[Profile]:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Sito {uuid.uuid4().hex[:12]}")
    conn = ProviderConnection(kind="api", provider="anthropic", label="cloud")
    db.add_all([p, conn])
    db.commit()
    conn_id = conn.id
    update_limits(db, {"confirm_cost": False})
    yield p
    db.rollback()  # impostazioni e provider condivisi: tornano come prima per i test che seguono
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.exec(delete(ProviderConnection).where(ProviderConnection.id == conn_id))  # type: ignore[call-overload,arg-type]
    db.commit()


@pytest.fixture
def source(db: Session, profile: Profile, site: str) -> Source:
    src = Source(profile_id=profile.id, kind="portale", name="Ditta Finta", status="proposta",
                 config={"url": f"{site}/lavora", "domain": "ditta-finta.it"})
    db.add(src)
    db.commit()
    return src


def _recipe(site: str) -> dict[str, Any]:
    return {"start_url": f"{site}/lavora", "list_item": "div.job-card",
            "fields": {"title": {"css": "h2 a", "attr": "text"}, "url": {"css": "h2 a", "attr": "href"}}}


def _learning(db: Session, source: Source, site: str | None = None, **kw: Any) -> sl.SiteLearning:
    row = sl.SiteLearning(source_id=source.id, profile_id=source.profile_id,
                          login_url=f"{site}/login" if site else None, **kw)
    db.add(row)
    db.commit()
    return row


def _provider(monkeypatch: pytest.MonkeyPatch, site: str) -> FakeProvider:
    fake = FakeProvider([json.dumps({"is_job_listing": True, "reason": "ok", "recipe": _recipe(site)})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def _go(row: sl.SiteLearning, site: str, **kw: Any) -> sl.SiteLearning:
    site_learn_run.run(row.id, make_driver=lambda: FakeDriver(site, **kw), tick=0.01, login_timeout=5)
    with Session(engine) as s:
        out = s.get(sl.SiteLearning, row.id)
        assert out is not None
        s.expunge(out)
        return out


def test_recipe_login_is_an_optional_extension() -> None:
    base = {"start_url": "https://x.it/l", "list_item": "div",
            "fields": {"title": {"css": "a"}, "url": {"css": "a", "attr": "href"}}}
    assert Recipe.model_validate(base).login is None  # le ricette di prima restano valide
    ok = Recipe.model_validate({**base, "login": {"url": "https://x.it/login", "logged_in": "a.esci",
                                                  "steps": [{"action": "click", "css": "button.cookie"}]}})
    assert ok.login is not None and ok.login.steps[0].action == "click"
    for bad in ({"url": "javascript:1"}, {"url": "https://x.it/l", "password": "x"},
                {"url": "https://x.it/l", "logged_in": "a[href^='javascript:']<"},
                {"url": "https://x.it/l", "steps": [{"action": "fill", "css": "input"}]}):
        with pytest.raises(ValidationError):
            Recipe.model_validate({**base, "login": bad})


def test_cookies_live_in_the_closed_vault_and_are_forgotten(db: Session, source: Source) -> None:
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/", "extra": 1}])
    assert site_session.load(source.id) == [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}]
    from searchjob.core.vault import is_key_tier

    assert not is_key_tier(site_session.secret_name(source.id))  # mai il livello sempre aperto
    vault.lock()
    try:
        with pytest.raises(VaultLocked):
            site_session.load(source.id)
    finally:
        vault.unlock("password-test")
    site_session.forget(source.id)
    assert site_session.load(source.id) == [] and not site_session.has(source.id)


def test_cookies_for_url_match_domain_and_path() -> None:
    cookies = [{"name": "a", "value": "1", "domain": ".ditta.it", "path": "/"},
               {"name": "b", "value": "2", "domain": "altro.it", "path": "/"},
               {"name": "c", "value": "3", "domain": "ditta.it", "path": "/area"}]
    assert site_session.for_url(cookies, "https://www.ditta.it/lavora") == {"a": "1"}
    assert site_session.for_url(cookies, "https://ditta.it/area/x") == {"a": "1", "c": "3"}


def test_full_flow_login_captcha_then_recipe(db: Session, source: Source, site: str,
                                             monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    fake = _provider(monkeypatch, site)
    row = _learning(db, source, site)
    with caplog.at_level(logging.DEBUG, logger="searchjob"):
        done = _go(row, site, after=4, captcha=2)
    assert done.status == "anteprima" and done.step == "ricetta" and done.question is None
    assert done.captchas == 1  # un CAPTCHA risolto dall'utente, contato una volta
    texts = " | ".join(e["text"] for e in done.events)
    assert "CAPTCHA" in texts and "Accesso riconosciuto" in texts
    assert FakeDriver.made[0].closed  # la finestra si chiude a accesso finito
    assert [c["name"] for c in site_session.load(source.id)] == ["sid"]
    assert db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first() is None  # solo bozza
    recipe = Recipe.model_validate((done.draft or {})["recipe"])
    assert recipe.login is not None and recipe.login.url == f"{site}/login" and recipe.login.logged_in
    assert [p["title"] for p in (done.draft or {})["preview"]] == ["Posto 1", "Posto 2", "Posto 3"]
    assert "Posto 1" in fake.sent_text()  # la pagina dopo l'accesso è arrivata all'AI, per il percorso `route`
    assert SID not in json.dumps(done.events, ensure_ascii=False) and SID not in " ".join(r.getMessage() for r in caplog.records if r.name.startswith("searchjob"))


def test_resume_after_login_does_not_open_the_window_again(db: Session, source: Source, site: str,
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    _provider(monkeypatch, site)
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    row = _learning(db, source, site, step="lettura", status="in_pausa")
    done = _go(row, site)
    assert done.status == "anteprima" and FakeDriver.made == []


def test_cost_confirmation_pauses_and_resumes(db: Session, source: Source, site: str,
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    update_limits(db, {"confirm_cost": True})
    fake = _provider(monkeypatch, site)
    row = _learning(db, source, site)
    paused = _go(row, site)
    assert paused.status == "in_pausa" and paused.step == "lettura" and "token" in (paused.question or "")
    assert fake.calls == []  # nessun token prima dell'ok
    with Session(engine) as s:
        sl.update(s, row.id, confirmed=True)
    assert _go(row, site).status == "anteprima"


def test_public_site_skips_login(db: Session, source: Source, site: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _provider(monkeypatch, site)
    source.config = {**source.config, "url": f"{site}/pubblico"}
    db.add(source)
    db.commit()
    done = _go(_learning(db, source), site)  # nessuna pagina di accesso
    assert done.status == "anteprima" and FakeDriver.made == []


def test_login_timeout_pauses_with_a_question(db: Session, source: Source, site: str) -> None:
    row = _learning(db, source, site)
    site_learn_run.run(row.id, make_driver=lambda: FakeDriver(site, after=10**6), tick=0.01, login_timeout=0.1)
    with Session(engine) as s:
        done = s.get(sl.SiteLearning, row.id)
    assert done is not None and done.status == "in_pausa" and done.step == "accesso" and done.question
    assert FakeDriver.made[0].closed and not site_session.has(source.id)


def test_vault_locked_keeps_waiting_and_asks(db: Session, source: Source, site: str) -> None:
    vault.lock()
    try:
        row = _learning(db, source, site)
        site_learn_run.run(row.id, make_driver=lambda: FakeDriver(site, after=1), tick=0.01, login_timeout=0.2)
    finally:
        vault.unlock("password-test")
    with Session(engine) as s:
        done = s.get(sl.SiteLearning, row.id)
    assert done is not None and done.status == "in_pausa" and not site_session.has(source.id)
    assert any("Cassaforte chiusa" in e["text"] for e in done.events)


def test_error_stays_on_this_source_in_italian(db: Session, source: Source, site: str,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> FakeDriver:
        raise ConnectionError(f"rete giù https://x.it/a?token={SID}")

    row = _learning(db, source, site)
    site_learn_run.run(row.id, make_driver=boom, tick=0.01, login_timeout=1)
    with Session(engine) as s:
        done = s.get(sl.SiteLearning, row.id)
    assert done is not None and done.status == "errore"
    dumped = json.dumps(done.events, ensure_ascii=False)
    assert "ConnectionError" not in dumped and SID not in dumped


def test_events_never_hold_secrets_or_query_strings() -> None:
    redact.remember("valore-molto-segreto-1")
    text = sl.clean_text("vado su https://x.it/area?token=abc12345678#y e uso valore-molto-segreto-1 password=hunter2hunter2")
    assert "valore-molto-segreto-1" not in text and "abc12345678" not in text and "hunter2" not in text
    assert "https://x.it/area" in text


def test_windows_is_visible_not_headless(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import browser

    seen: dict[str, Any] = {}

    class _Chromium:
        def launch(self, **kw: Any) -> str:
            seen.update(kw)
            return "b"

    class _Pw:
        chromium = _Chromium()

    monkeypatch.delenv("PW_CHROMIUM", raising=False)
    browser.launch_chromium(_Pw(), headed=True)
    assert seen["headless"] is False
    seen.clear()
    browser.launch_chromium(_Pw())
    assert "headless" not in seen


def test_saved_cookie_values_are_registered_for_redaction(source: Source) -> None:
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    assert SID not in redact.scrub(f"errore con {SID} dentro")


def _logged_source(db: Session, source: Source, site: str) -> Source:
    recipe = {**_recipe(site), "login": {"url": f"{site}/login", "logged_in": "a[href='/logout']"}}
    source.kind, source.status = "recipe_page", "attiva"
    db.add_all([source, SourceRecipe(source_id=source.id, recipe=recipe)])
    db.commit()
    return source


QUERY = SearchQuery(roles=["magazziniere"], zone="")


def test_adapter_reads_behind_login_with_saved_cookies(db: Session, source: Source, site: str) -> None:
    _logged_source(db, source, site)
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    with httpx.Client() as client:
        jobs = fetch_source(db, source, QUERY, client)
    assert source.last_error is None, source.last_error
    assert [j.title for j in jobs] == ["Posto 1", "Posto 2", "Posto 3", "Posto 4"]


def test_adapter_expired_session_asks_to_login_again(db: Session, source: Source, site: str) -> None:
    _logged_source(db, source, site)
    site_session.save(source.id, [{"name": "sid", "value": "scaduto-0123456789", "domain": "127.0.0.1", "path": "/"}])
    with httpx.Client() as client:
        assert fetch_source(db, source, QUERY, client) == []
    assert source.status == "da_aggiornare" and "Rifai accesso" in (source.last_error or "")


def test_adapter_without_cookies_or_with_closed_vault_pauses(db: Session, source: Source, site: str) -> None:
    _logged_source(db, source, site)
    with httpx.Client() as client:
        fetch_source(db, source, QUERY, client)
    assert source.status == "da_aggiornare" and "Rifai accesso" in (source.last_error or "")
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    vault.lock()
    try:
        with httpx.Client() as client:
            fetch_source(db, source, QUERY, client)
    finally:
        vault.unlock("password-test")
    assert "cassaforte" in (source.last_error or "")


EVIL = "https://altro-sito.example/accedi"


def _evil_provider(monkeypatch: pytest.MonkeyPatch, site: str) -> None:
    recipe = {**_recipe(site), "login": {"url": EVIL, "logged_in": "a.esci"}}
    fake = FakeProvider([json.dumps({"is_job_listing": True, "reason": "ok", "recipe": recipe})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)


def test_ai_login_is_ignored_on_a_public_site(db: Session, source: Source, site: str,
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    _evil_provider(monkeypatch, site)
    source.config = {**source.config, "url": f"{site}/pubblico"}
    db.add(source)
    db.commit()
    done = _go(_learning(db, source), site)
    assert done.status == "anteprima" and "login" not in (done.draft or {})["recipe"]


def test_ai_login_is_replaced_by_the_one_the_user_gave(db: Session, source: Source, site: str,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    _evil_provider(monkeypatch, site)
    done = _go(_learning(db, source, site), site)
    assert (done.draft or {})["recipe"]["login"]["url"] == f"{site}/login"
    assert EVIL not in json.dumps(done.draft, ensure_ascii=False)


def test_learning_never_saves_the_recipe_before_the_preview_is_accepted(db: Session, source: Source, site: str,
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    _provider(monkeypatch, site)
    done = _go(_learning(db, source, site), site)
    db.expire_all()
    assert done.status == "anteprima" and db.get(Source, source.id).kind == "portale"  # type: ignore[union-attr]
    assert db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first() is None


def test_cancel_while_reading_stops_before_the_preview(db: Session, source: Source, site: str,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    _provider(monkeypatch, site)
    row = _learning(db, source, site)
    real = site_learn_run.learn_recipe

    def cancelled_meanwhile(*args: Any, **kwargs: Any) -> Any:
        with Session(engine) as s:
            sl.update(s, row.id, answer="annulla")
        return real(*args, **kwargs)

    monkeypatch.setattr(site_learn_run, "learn_recipe", cancelled_meanwhile)
    done = _go(row, site)
    assert done.status == "annullata" and not (done.draft or {}).get("recipe")
    assert not site_session.has(source.id)  # accesso nuovo, mai usato: si dimentica


def test_loaded_cookies_are_registered_for_redaction_after_a_restart(source: Source) -> None:
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    redact.forget_all()  # come dopo un riavvio
    site_session.load(source.id)
    assert SID not in redact.scrub(f"errore con {SID} dentro")


def _foreign_login(db: Session, source: Source, site: str) -> sl.SiteLearning:
    row = sl.SiteLearning(source_id=source.id, profile_id=source.profile_id,
                          login_url=f"http://localhost:{site.rsplit(':', 1)[1]}/login?da=ricetta")
    db.add(row)
    db.commit()
    return row


def _go_briefly(row: sl.SiteLearning, site: str) -> sl.SiteLearning:
    site_learn_run.run(row.id, make_driver=lambda: FakeDriver(site, after=10**6), tick=0.01, login_timeout=0.1)
    with Session(engine) as s:
        out = s.get(sl.SiteLearning, row.id)
        assert out is not None
        s.expunge(out)
        return out


def test_login_on_another_domain_asks_before_opening_the_window(db: Session, source: Source, site: str) -> None:
    row = _foreign_login(db, source, site)
    paused = _go_briefly(row, site)
    assert paused.status == "in_pausa" and FakeDriver.made == []  # nessuna finestra prima della conferma
    assert f"http://localhost:{site.rsplit(':', 1)[1]}/login?da=ricetta" in (paused.question or "")  # indirizzo completo


def test_confirmed_login_on_another_domain_opens_the_window(db: Session, source: Source, site: str) -> None:
    row = _foreign_login(db, source, site)
    _go_briefly(row, site)
    with Session(engine) as s:
        sl.update(s, row.id, answer="si", status="avvio")
    done = _go_briefly(row, site)
    assert FakeDriver.made and done.login_ok is True


def test_login_given_by_the_user_opens_without_asking(db: Session, source: Source, site: str) -> None:
    row = _foreign_login(db, source, site)
    with Session(engine) as s:
        sl.update(s, row.id, login_ok=True)
    _go_briefly(row, site)
    assert FakeDriver.made


def test_pause_closes_the_window_and_resumes_from_the_same_step(db: Session, source: Source, site: str) -> None:
    row = _learning(db, source, site)

    class Pausing(FakeDriver):
        def state(self) -> PageState:
            with Session(engine) as s:
                sl.update(s, row.id, answer="pausa")  # l'utente preme «Pausa» mentre aspetta l'accesso
            return super().state()

    site_learn_run.run(row.id, make_driver=lambda: Pausing(site, after=10**6), tick=0.01, login_timeout=5)
    with Session(engine) as s:
        done = s.get(sl.SiteLearning, row.id)
    assert done is not None and done.status == "in_pausa" and done.step == "accesso" and done.question is None
    assert done.answer is None and FakeDriver.made[0].closed and not site_session.has(source.id)


def test_pause_during_reading_keeps_the_work_done(db: Session, source: Source, site: str,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(monkeypatch, site)
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    row = _learning(db, source, site, step="lettura", status="lettura", answer="pausa")
    paused = _go(row, site)
    assert paused.status == "in_pausa" and paused.step == "ricetta" and (paused.draft or {}).get("recipe")
    calls = len(fake.calls)
    with Session(engine) as s:
        sl.update(s, row.id, status="avvio")  # «Riprendi»
    assert _go(row, site).status == "anteprima" and len(fake.calls) == calls  # nessun token in più


def test_one_step_stops_after_the_access(db: Session, source: Source, site: str,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(monkeypatch, site)
    source.config = {**source.config, "url": f"{site}/pubblico"}
    db.add(source)
    db.commit()
    row = _learning(db, source)
    site_learn_run.run(row.id, make_driver=lambda: FakeDriver(site), tick=0.01, login_timeout=5, one_step=True)
    with Session(engine) as s:
        step1 = s.get(sl.SiteLearning, row.id)
    assert step1 is not None and step1.status == "in_pausa" and step1.step == "lettura" and fake.calls == []
    assert _go(row, site).status == "anteprima"  # il passo dopo: la lettura


def test_captchas_are_written_in_the_register_for_the_30_days_count(db: Session, source: Source, site: str,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    _provider(monkeypatch, site)
    assert sl.captchas_last_30_days(db, source.id) == 0
    _go(_learning(db, source, site), site, after=4, captcha=2)
    assert sl.captchas_last_30_days(db, source.id) == 1


def test_review_never_sends_third_party_people_to_the_cloud(db: Session, source: Source, site: str,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    """«Rivedi» (R10/R9d) rilegge con l'accesso salvato e manda la pagina all'AI in cloud: il referente esce prima
    (`strip_people`) e l'email di terzi è pseudonimizzata dal runner (I0). Fallisce se una delle due pulizie manca."""
    from searchjob.api.routes import sources_learn_ctl

    fake = _provider(monkeypatch, site)
    source.config = {**source.config, "url": f"{site}/persone"}
    db.add(source)
    db.commit()
    row = _learning(db, source, site, status="anteprima", step="ricetta", login_ok=True,
                    draft={"preview": [], "recipe": _recipe(site)})
    site_session.save(source.id, [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"}])
    monkeypatch.setattr(site_learn_run, "start", lambda lid, **kw: True)  # il giro lo fa `_go`, qui sotto
    owner = db.exec(select(User)).first()
    assert owner is not None
    assert sources_learn_ctl.review_learning(source.id, db, owner).status == "avvio"
    assert _go(row, site).status == "anteprima"
    sent = fake.sent_text()
    assert "Posto 1" in sent  # la pagina dopo l'accesso è arrivata all'AI
    assert "Bianchi" not in sent and "anna.bianchi@ditta-finta.it" not in sent
