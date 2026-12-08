"""`run_form` con la riesecuzione (spec invio automatico §4.4, §6.3, §13 «Mai due invii»): browser e pagina finti,
ricetta vera nel database, nessun invio."""

import json
import tempfile
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications import claims, gate
from searchjob.applications.claims import SendClaim
from searchjob.applications.forms import first_recipe, network, outcome, recipe, relearn
from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.agent import MORE_STEPS, FormResult
from searchjob.applications.forms.drift import Element
from searchjob.applications.forms.fields import FormField, profile_answers
from searchjob.applications.forms.recipe import FieldRule, Locator, RecipeStep
from searchjob.applications.forms.replay import ReplayResult
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.answers import Answer
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

URL = "https://lavora.ditta-finta.example/candidati"
SITE = "lavora.ditta-finta.example"


def _step(name: str, *, last: bool = False) -> RecipeStep:
    fp_strict, fp_seq = recipe.step_fingerprint([Element("textbox", name, "text", True)])
    rule = FieldRule(canonical="nome", role="textbox", name=name, kind="text", required=True,
                     locators=[Locator(by="label", value=name)], mapped_by="regole")
    return RecipeStep(fields=[rule], advance=Locator(by="role", value="button", name="Invia" if last else "Avanti"),
                      end_signal="" if last else "Passo 2", fp_strict=fp_strict, fp_seq=fp_seq)


@dataclass
class Fake:
    """Browser finto: registra aperture e corse; `replay_does` decide cosa fa la riesecuzione."""
    launched: int = 0
    replays: int = 0
    fills: int = 0
    prepared: int = 0
    submitted: list[tuple[str, dict[str, Any], float]] = field(default_factory=list)
    replay_does: Callable[..., ReplayResult] | None = None


class _Page:
    url = URL

    def set_default_timeout(self, _ms: float) -> None:
        pass

    def on(self, _event: str, _fn: Any) -> None:
        pass


class _Browser:
    def close(self) -> None:
        pass


class _Playwright:
    def __enter__(self) -> _Playwright:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None


@pytest.fixture()
def env(db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    fake = Fake()
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)  # come dopo I11
    monkeypatch.setattr(gate, "final", lambda session, app, filled, auto: None)
    update_settings(db, {"auto_apply": True})

    def files(_s: Session, _p: Profile, _j: Job) -> dict[str, str]:
        fake.prepared += 1
        folder = Path(tempfile.mkdtemp(dir=tmp_path))
        (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
        return {"cv": str(folder / "CV.pdf")}

    def launch(_p: object) -> _Browser:
        fake.launched += 1
        return _Browser()

    def replay(page: Any, url: str, row: Any, values: Any, files: Any, **hooks: Any) -> ReplayResult:  # noqa: ARG001
        fake.replays += 1
        assert fake.replay_does is not None
        return fake.replay_does(**hooks)

    def fill(*_a: Any, **_k: Any) -> FormResult:
        fake.fills += 1
        return FormResult("serve_intervento", "Campi da compilare a mano: Patente")

    monkeypatch.setattr(form_run, "prepare_files", files)
    monkeypatch.setattr(form_run, "launch_chromium", launch)
    monkeypatch.setattr(form_run, "new_page", lambda _b: _Page())
    monkeypatch.setattr("playwright.sync_api.sync_playwright", lambda: _Playwright())
    monkeypatch.setattr(form_run, "open_and_replay", replay)
    monkeypatch.setattr(form_run, "open_and_fill", fill)
    monkeypatch.setattr(tasks, "submit", lambda kind, payload, delay=0: fake.submitted.append((kind, payload, delay)))
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name="Lucia Verdi", sheet={"basics": {"name": "Lucia Verdi"}})
    db.add(profile)
    db.commit()
    row = recipe.save_version(db, owner.id, "sito", SITE, [_step("Nome *"), _step("Motivazione *", last=True)])
    yield {"db": db, "profile": profile, "fake": fake, "recipe": row}
    update_settings(db, {"auto_apply": False})


def _app(env: dict[str, Any], company: str = "Ditta Finta", *, claim_at: datetime | None = None) -> Application:
    db = env["db"]
    job = Job(profile_id=env["profile"].id, source="ats", url=URL,
              data={"title": "Magazziniere", "company": company, "apply_channel": "form", "apply_url": URL})
    db.add(job)
    db.commit()
    app = Application(profile_id=env["profile"].id, job_id=job.id, status="in_compilazione", channel="form")
    db.add(app)
    db.commit()  # prima la candidatura: claim ed eventi la citano
    db.add(ApplicationEvent(application_id=app.id, kind="in_compilazione"))
    db.add(SendClaim(profile_id=env["profile"].id, application_id=app.id, company_norm=company.lower(), host=SITE,
                     created_at=claim_at or datetime.now(UTC) - timedelta(hours=1)))  # di serie fuori dal ritmo
    db.commit()
    return app


def _kinds(db: Session, app: Application) -> list[str]:
    return [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                                    .order_by(ApplicationEvent.created_at))]


def _claim_active(db: Session, app: Application) -> bool:
    db.expire_all()
    return db.exec(select(SendClaim).where(SendClaim.application_id == app.id)).one().active


def _sends(**hooks: Any) -> ReplayResult:
    """Come `replay`: un «Avanti» prudente, poi il cancello; con un suo no nessun clic e il suo codice."""
    hooks["on_advance"](0, True)
    if (block := hooks["before_submit"]([])) is not None:
        return ReplayResult(False, 2, block.reason, block.code, None)
    return ReplayResult(submitted=True, step=2, reason=None, code=None,
                        evidence=outcome.Evidence(page=True, request=False, email=None))


def _fails_after_commit(**hooks: Any) -> ReplayResult:
    hooks["on_advance"](0, True)
    return ReplayResult(False, 2, "Il modulo è cambiato al passo 2", "altro", None)


def _fails_first(**_hooks: Any) -> ReplayResult:
    return ReplayResult(False, 1, "Campo «Nome *» non trovato nel modulo: completalo tu", "altro", None)


def test_replay_runs_only_with_the_switch_on(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    monkeypatch.setattr(gate, "REGISTERED_PIECES", frozenset())  # un pezzo mancante: interruttore spento
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert (app.status, app.reason) == ("serve_intervento", gate.SWITCHED_OFF)
    assert fake.replays == 0 and fake.fills == 0 and fake.launched == 0  # il task in coda non apre il browser
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    update_settings(db, {"auto_apply": False})  # tutti i pezzi, ma «Da solo» spento dal capo
    form_run.run_form(db, _app(env, "Altra Ditta"), True, auto=True)
    assert fake.replays == 0 and fake.launched == 0
    update_settings(db, {"auto_apply": True})
    form_run.run_form(db, _app(env, "Terza Ditta"), True, auto=False)  # invio confermato dal capo: mai la ricetta
    assert fake.replays == 0 and fake.fills == 1


def test_switched_off_while_checking_the_pace_never_replays(env: dict[str, Any],
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    """«Da solo» spento dopo la prima fermata e prima di scegliere la ricetta: la ricetta non si riesegue."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends

    def switch_off(*_args: Any, **_kwargs: Any) -> None:
        update_settings(db, {"auto_apply": False})

    monkeypatch.setattr(claims, "pace_wait", switch_off)
    form_run.run_form(db, _app(env), True, auto=True)
    assert fake.replays == 0 and fake.fills == 1


def test_replay_sends_once_and_marks_the_started_path(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "inviata" and app.sent_at is not None and fake.replays == 1
    kinds = _kinds(db, app)
    assert kinds.index("percorso_avviato") < kinds.index("invio_in_corso") < kinds.index("inviata")
    assert "esito" in kinds and _claim_active(db, app)  # inviata: l'azienda resta occupata


def test_replay_sent_keeps_the_ad_and_the_cv_as_they_left(env: dict[str, Any]) -> None:
    """R10a anche per la riesecuzione: annuncio e CV com'erano all'invio, come per il modulo compilato."""
    from searchjob.applications.snapshot import read_cv
    from searchjob.core.vault import vault

    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    vault.reset()
    vault.setup("password-test")
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "inviata" and app.job_snapshot is not None
    assert read_cv(app) == b"%PDF-1.4 finto"
    vault.lock()  # la cassaforte si richiude durante il modulo: la candidatura partita resta «inviata»
    again = form_run.run_form(db, _app(env, "Altra Ditta"), True, auto=True)
    assert again.status == "inviata" and again.job_snapshot is not None and again.cv_snapshot is None
    assert "invio_in_corso" in _kinds(db, again)


@pytest.mark.parametrize("trouble", ["vault", "disk"])
def test_screenshots_that_cannot_be_saved_never_leave_a_sent_form_in_progress(
        env: dict[str, Any], monkeypatch: pytest.MonkeyPatch, trouble: str) -> None:
    """Le immagini si salvano cifrate: con la cassaforte richiusa durante la riesecuzione, o il disco pieno, il modulo
    partito resta «inviata» (mai «in_compilazione»), senza le immagini."""
    from searchjob.applications.forms import run as run_mod
    from searchjob.core.vault import vault

    db, fake = env["db"], env["fake"]

    def sends_with_shots(**hooks: Any) -> ReplayResult:
        result = _sends(**hooks)
        result.screenshots = [b"png-finto-1", b"png-finto-2"]
        if trouble == "vault":
            vault.lock()
        return result

    if trouble == "disk":
        def full(*_a: Any, **_k: Any) -> str:
            raise OSError("disco pieno")

        monkeypatch.setattr(run_mod, "save_file", full)
    fake.replay_does = sends_with_shots
    vault.reset()
    vault.setup("password-test")
    app = form_run.run_form(db, _app(env), True, auto=True)
    db.expire_all()
    assert app.status == "inviata", app.reason
    assert "screenshot" not in _kinds(db, app) and _claim_active(db, app)


def test_a_free_step_does_not_mark_the_started_path(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]

    def free(**hooks: Any) -> ReplayResult:
        hooks["on_advance"](0, False)
        return _fails_first()

    fake.replay_does = free
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert "percorso_avviato" not in _kinds(db, app)


def test_failure_after_a_committing_step_is_uncertain_and_never_retried(env: dict[str, Any]) -> None:
    """Pagina «salva al primo Avanti», passo 2 che fallisce: nessuna seconda corsa, esito incerto."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = _fails_after_commit
    app = _app(env)
    app = form_run.run_form(db, app, True, auto=True)
    assert app.status == "serve_intervento" and "verifica sul sito" in (app.reason or "")
    assert recipe.current(db, env["recipe"].owner_id, "sito", SITE).status == "nuova"  # type: ignore[union-attr]
    assert _claim_active(db, app)  # forse registrata: l'azienda non torna libera
    app.status = "in_compilazione"  # il task riparte (crash, «Riprova» del task): nessuna corsa nuova
    db.add(app)
    db.commit()
    again = form_run.run_form(db, app, True, auto=True)
    assert again.status == "serve_intervento" and fake.replays == 1 and fake.launched == 1 and fake.prepared == 1


def test_failure_before_any_committing_step_relearns_and_frees_the_company(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _fails_first
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "serve_intervento" and "non trovato" in (app.reason or "")
    assert recipe.current(db, env["recipe"].owner_id, "sito", SITE).status == "da_reimparare"  # type: ignore[union-attr]
    assert not _claim_active(db, app)


def test_a_question_without_answer_in_the_replay_goes_to_the_boss_queue(env: dict[str, Any]) -> None:
    """Riesecuzione ferma su una domanda senza risposta (§4.5): come nella compilazione senza ricetta, la domanda va
    in coda nella banca risposte, il capo riceve la fermata e la ricetta non si reimpara."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = lambda **_h: ReplayResult(False, 2, "Manca la risposta per «Motivazione *»",
                                                 "domanda_senza_risposta", None, unanswered="Motivazione *")
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "serve_intervento" and app.stop_code == "domanda_senza_risposta"
    queued = db.exec(select(Answer).where(Answer.profile_id == env["profile"].id, Answer.pending)).all()
    assert [a.question for a in queued] == ["Motivazione *"]
    assert recipe.current(db, env["recipe"].owner_id, "sito", SITE).status == "nuova"  # type: ignore[union-attr]


def test_a_gate_block_keeps_its_code_and_does_not_relearn(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    monkeypatch.setattr(gate, "final", lambda session, app, filled, auto: gate.Block(
        code="selezionatore", reason="Il selezionatore ha bloccato la candidatura"))
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "serve_intervento" and (app.reason or "").startswith("Il selezionatore ha bloccato")
    assert "verifica sul sito" in (app.reason or "")  # un «Avanti» prudente era già superato: il capo lo sa
    assert recipe.current(db, env["recipe"].owner_id, "sito", SITE).status == "nuova"  # type: ignore[union-attr]
    assert fake.replays == 1 and _claim_active(db, app)


def test_crash_after_a_committing_step_never_runs_again(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    app = _app(env)
    db.add(ApplicationEvent(application_id=app.id, kind="percorso_avviato", detail="Passo 1"))
    db.commit()
    app = form_run.run_form(db, app, True, auto=True)
    assert app.status == "serve_intervento" and "verifica sul sito" in (app.reason or "")
    assert (fake.launched, fake.prepared, fake.replays) == (0, 0, 0)
    assert _claim_active(db, app)


def test_pace_per_site_defers_before_opening_the_browser(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    _app(env, "Prima Ditta", claim_at=datetime.now(UTC) - timedelta(minutes=5))
    second = _app(env, "Seconda Ditta", claim_at=datetime.now(UTC))
    app = form_run.run_form(db, second, True, "https://www.lavora.ditta-finta.example/candidati", auto=True)
    assert app.status == "in_compilazione" and (fake.launched, fake.prepared) == (0, 0)
    [(kind, payload, delay)] = fake.submitted
    assert kind == "application.form" and payload["application_id"] == str(second.id) and payload["auto"] is True
    assert payload["url"] == "https://www.lavora.ditta-finta.example/candidati"  # la stessa pagina dell'anteprima
    assert 14 * 60 < delay <= 15 * 60
    assert "rimandata" in _kinds(db, app) and _claim_active(db, app)  # rimandata: l'azienda resta presa


def test_pace_never_makes_the_first_of_two_queued_forms_wait(env: dict[str, Any]) -> None:
    """Due moduli allo stesso sito messi in coda insieme: aspetta solo il secondo (non si aspettano a vicenda)."""
    db = env["db"]
    now = datetime.now(UTC)
    first = _app(env, "Prima Ditta", claim_at=now - timedelta(minutes=1))
    second = _app(env, "Seconda Ditta", claim_at=now)
    pid = env["profile"].id
    assert claims.pace_wait(db, pid, SITE, 20, app_id=first.id, now=now) is None
    assert claims.pace_wait(db, pid, SITE, 20, app_id=second.id, now=now) is not None


def test_pace_does_not_apply_to_a_send_confirmed_by_the_capo(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]
    _app(env, "Prima Ditta", claim_at=datetime.now(UTC) - timedelta(minutes=5))
    form_run.run_form(db, _app(env, "Seconda Ditta", claim_at=datetime.now(UTC)), True, auto=False)
    assert fake.submitted == [] and fake.launched == 1


def test_same_payload_twice_sends_once(env: dict[str, Any]) -> None:
    fake = env["fake"]
    fake.replay_does = _sends
    app = _app(env)
    payload = {"application_id": str(app.id), "submit": True, "url": None, "auto": True}
    assert form_run.run_form_task(payload) == {"status": "inviata"}
    assert form_run.run_form_task(payload) == {"saltata": True}
    assert fake.replays == 1


def test_claim_is_released_only_when_nothing_may_have_left(env: dict[str, Any],
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    stopped = form_run.run_form(db, _app(env), True, auto=False)  # fermato prima del clic
    assert stopped.status == "serve_intervento" and not _claim_active(db, stopped)

    def clicked(*_a: Any, before_submit: Any, **_k: Any) -> FormResult:
        fake.fills += 1
        assert before_submit([]) is None  # scrive `invio_in_corso`, poi il sito non conferma
        return FormResult("serve_intervento", "Il sito non ha confermato l'invio: controlla la pagina")

    monkeypatch.setattr(form_run, "open_and_fill", clicked)
    maybe = form_run.run_form(db, _app(env, "Altra Ditta"), True, auto=False)
    assert maybe.status == "serve_intervento" and _claim_active(db, maybe)  # forse partita: resta presa


def test_crash_inside_the_task_releases_only_an_unsent_claim(env: dict[str, Any],
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]

    def boom(*_a: Any, **_k: Any) -> Application:
        raise RuntimeError("guasto finto")

    monkeypatch.setattr(form_run, "_run_form", boom)
    app = _app(env)
    payload = {"application_id": str(app.id), "submit": True, "url": None, "auto": True}
    assert form_run.run_form_task(payload) == {"status": "serve_intervento"}
    assert not _claim_active(db, app)
    started = _app(env, "Altra Ditta")
    db.add(ApplicationEvent(application_id=started.id, kind="percorso_avviato"))
    db.commit()
    form_run.run_form_task({**payload, "application_id": str(started.id)})
    assert _claim_active(db, started)


def test_two_confirmed_quiet_runs_free_the_first_step(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    monkeypatch.setattr(outcome, "verdict", lambda e: "confermata")

    def quiet(**hooks: Any) -> ReplayResult:
        hooks["on_advance"](0, True)
        hooks["log"].mark(1)
        hooks["log"].seen(_Resp("https://lavora.ditta-finta.example/api/jobs/7/applications"))
        return _sends(**hooks)

    fake.replay_does = quiet
    for company in ("Prima Ditta", "Seconda Ditta"):
        form_run.run_form(db, _app(env, company), True, auto=True)
    steps = recipe.steps_of(recipe.current(db, env["recipe"].owner_id, "sito", SITE))  # type: ignore[arg-type]
    assert [s.commits_on_advance for s in steps] == [False, True]
    assert steps[-1].submit_request == "lavora.ditta-finta.example/api/jobs/{n}/applications"


def test_an_uncertain_run_breaks_the_streak_of_quiet_runs(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Due corse confermate *consecutive* (§4.3): un esito incerto in mezzo riporta il passo prudente."""
    db, fake = env["db"], env["fake"]
    verdicts = iter(["confermata", "incerto", "confermata"])
    monkeypatch.setattr(outcome, "verdict", lambda e: next(verdicts))

    def quiet(**hooks: Any) -> ReplayResult:
        hooks["log"].mark(1)
        hooks["log"].seen(_Resp("https://lavora.ditta-finta.example/api/jobs/7/applications"))
        return _sends(**hooks)

    fake.replay_does = quiet
    for company in ("Prima Ditta", "Seconda Ditta", "Terza Ditta"):
        form_run.run_form(db, _app(env, company), True, auto=True)
    steps = recipe.steps_of(recipe.current(db, env["recipe"].owner_id, "sito", SITE))  # type: ignore[arg-type]
    assert [s.commits_on_advance for s in steps] == [True, True] and steps[0].quiet_runs == 1


@dataclass
class _Req:
    url: str
    method: str = "POST"
    post_data_buffer: bytes = b"invio=1"


class _Resp:
    status = 201

    def __init__(self, url: str) -> None:
        self.request = _Req(url)


def test_before_a_committing_next_the_gate_runs_without_the_send_mark(env: dict[str, Any],
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    asked: list[bool] = []

    def final(session: Session, app: Application, filled: list[Any], auto: bool) -> gate.Block:
        asked.append(auto)
        return gate.Block(code="selezionatore", reason="Il selezionatore ha bloccato la candidatura")

    monkeypatch.setattr(gate, "final", final)

    def checks_first(**hooks: Any) -> ReplayResult:
        block = hooks["before_advance"]([])
        assert block is not None  # come `replay`: nessun «Avanti», nessun segno
        return ReplayResult(False, 1, block.reason, block.code, None)

    fake.replay_does = checks_first
    app = form_run.run_form(db, _app(env), True, auto=True)
    kinds = _kinds(db, app)
    assert asked == [True] and "invio_in_corso" not in kinds and "percorso_avviato" not in kinds
    assert app.reason == "Il selezionatore ha bloccato la candidatura" and not _claim_active(db, app)
    assert recipe.current(db, env["recipe"].owner_id, "sito", SITE).status == "nuova"  # type: ignore[union-attr]


def test_the_agent_asks_the_gate_before_next_too(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    seen: list[Any] = []

    def fill(*_a: Any, before_advance: Any, **_k: Any) -> FormResult:
        seen.append(before_advance([]))
        return FormResult("serve_intervento", "Fermato")

    monkeypatch.setattr(form_run, "open_and_fill", fill)
    app = form_run.run_form(db, _app(env), True, auto=False)
    assert seen == [None] and "invio_in_corso" not in _kinds(db, app)


def test_a_next_passed_by_the_agent_is_never_run_again(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Senza ricetta ogni «Avanti» può registrare la candidatura: dopo il sì del cancello resta `percorso_avviato`,
    il passo dopo che fallisce dà «esito incerto» e il task rilanciato non ricompila (mai due invii, §4.4)."""
    db, fake = env["db"], env["fake"]

    def fill(*_a: Any, before_advance: Any, **_k: Any) -> FormResult:
        fake.fills += 1
        assert before_advance([]) is None  # il cancello dice sì: l'«Avanti» parte
        return FormResult("serve_intervento", "Campi da compilare a mano: Patente")

    monkeypatch.setattr(form_run, "open_and_fill", fill)
    app = form_run.run_form(db, _app(env), True, auto=False)
    assert "percorso_avviato" in _kinds(db, app) and "invio_in_corso" not in _kinds(db, app)
    assert app.status == "serve_intervento" and "verifica sul sito" in (app.reason or "") and _claim_active(db, app)
    app.status = "in_compilazione"  # il task riparte o il capo conferma di nuovo: nessuna corsa nuova
    db.add(app)
    db.commit()
    again = form_run.run_form(db, app, True, auto=False)
    assert again.status == "serve_intervento" and fake.fills == 1 and fake.launched == 1


def test_a_preview_that_stops_before_next_says_so(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    monkeypatch.setattr(form_run, "open_and_fill", lambda *a, **k: FormResult("pronta", MORE_STEPS))
    monkeypatch.setattr(form_run, "_keep_approved", lambda *a: None)  # CV e lettera cifrati: qui senza cassaforte
    app = form_run.run_form(db, _app(env), False, auto=False)
    assert app.status == "pronta" and app.reason == MORE_STEPS
    assert "percorso_avviato" not in _kinds(db, app)


def test_the_final_phase_starts_only_after_the_gate_says_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    log = network.RequestLog(URL)
    phases: list[int] = []

    def fake_replay(_page: Any, _row: Any, _values: Any, _files: Any, *, before_submit: Any, **_k: Any) -> ReplayResult:
        before_submit([])
        phases.append(log.phase)
        return ReplayResult(False, 2, None, None, None)

    monkeypatch.setattr(form_run, "replay", fake_replay)
    monkeypatch.setattr(form_run, "_open", lambda page, url: lambda: None)
    row = SimpleNamespace(steps=[{}, {}])
    for answer in (gate.Block(code="selezionatore", reason="No"), None):
        form_run.open_and_replay(_Page(), URL, row, {}, {}, before_submit=lambda _f, a=answer: a,  # type: ignore[arg-type]
                                 before_advance=lambda _f: None, answer=lambda q, k: None,  # type: ignore[arg-type,return-value]
                                 on_advance=lambda i, c: None, log=log)
    assert phases == [-1, 1]  # col no del cancello nessun clic finale: la fase non cambia


def test_a_deferred_form_runs_only_from_its_own_task(env: dict[str, Any]) -> None:
    """Il rinvio per il ritmo lascia un solo task valido: quello vecchio, rilanciato, non apre nulla."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    _app(env, "Prima Ditta", claim_at=datetime.now(UTC) - timedelta(minutes=5))
    second = _app(env, "Seconda Ditta", claim_at=datetime.now(UTC))
    old = {"application_id": str(second.id), "submit": True, "url": None, "auto": True}
    assert form_run.run_form_task(old) == {"status": "in_compilazione"}
    [(_kind, payload, _delay)] = fake.submitted
    assert payload["turn"]
    assert form_run.run_form_task(old) == {"saltata": True} and fake.launched == 0
    db.expire_all()
    for claim in db.exec(select(SendClaim).where(SendClaim.application_id != second.id)):
        claim.created_at = datetime.now(UTC) - timedelta(hours=1)  # il ritmo ora è rispettato
        db.add(claim)
    db.commit()
    assert form_run.run_form_task(payload) == {"status": "inviata"} and fake.replays == 1


def test_a_task_with_a_turn_that_is_not_the_last_one_never_runs(env: dict[str, Any]) -> None:
    """Un task rimandato vale solo se il suo gettone è quello dell'ultimo rinvio: mai su una candidatura riaperta."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    app = _app(env)  # nessun rinvio: un gettone qualsiasi è di un giro vecchio
    stale = {"application_id": str(app.id), "submit": True, "url": None, "auto": True, "turn": str(uuid.uuid4())}
    assert form_run.run_form_task(stale) == {"saltata": True}
    db.add(ApplicationEvent(application_id=app.id, kind="rimandata", detail="Riprovo tra 5 minuti"))
    db.commit()
    assert form_run.run_form_task(stale) == {"saltata": True}  # gettone di un altro rinvio
    assert fake.launched == 0 and fake.replays == 0


def test_the_selector_reads_only_when_a_free_answer_is_new(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """A ogni passo i controlli sui campi; l'AI del Selezionatore solo se c'è una risposta libera nuova."""
    db, fake = env["db"], env["fake"]
    seen: list[list[str]] = []
    monkeypatch.setattr(gate, "final", lambda session, app, filled, auto: seen.append([f.text for f in filled]))
    name = gate.Filled("nome", "Lucia", "profilo", "profilo.nome", label="Nome")
    why = gate.Filled("aperta", "Mi piace la logistica.", "banca", "risposta-1", label="Perché noi?")
    other = gate.Filled("aperta", "Ho la patente B.", "banca", "risposta-2", label="Patente?")

    def steps(**hooks: Any) -> ReplayResult:
        assert hooks["before_advance"]([name, why]) is None
        assert hooks["before_advance"]([name, why]) is None  # niente di nuovo: solo i campi del profilo
        assert hooks["before_submit"]([name, why, other]) is None  # una risposta nuova: il Selezionatore rilegge tutto
        return ReplayResult(True, 3, None, None, outcome.Evidence(page=True, request=False, email=None))

    fake.replay_does = steps
    form_run.run_form(db, _app(env), True, auto=True)
    assert seen == [["Lucia", "Mi piace la logistica."], ["Lucia"],
                    ["Lucia", "Mi piace la logistica.", "Ho la patente B."]]


def test_a_recipe_update_error_after_the_send_keeps_it_sent(env: dict[str, Any],
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends

    def broken(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("database occupato")

    monkeypatch.setattr(recipe, "record_uncertain", broken)
    app = _app(env)
    payload = {"application_id": str(app.id), "submit": True, "url": None, "auto": True}
    assert form_run.run_form_task(payload) == {"status": "inviata"}
    assert _claim_active(db, app)


def test_a_new_recipe_with_fields_mapped_by_the_ai_is_not_replayed_alone(env: dict[str, Any]) -> None:
    """Ricetta `nuova` con un campo del mappatore: serve la conferma del capo una volta (§4.3, scelta 1C)."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = _sends
    step = _step("Nome *")
    llm = step.model_copy(update={"fields": [step.fields[0].model_copy(update={"mapped_by": "llm"})]})
    recipe.save_version(db, env["recipe"].owner_id, "sito", SITE, [llm, _step("Motivazione *", last=True)])
    form_run.run_form(db, _app(env), True, auto=True)
    assert fake.replays == 0 and fake.fills == 1


def test_profile_answers_of_an_empty_profile_are_empty() -> None:
    assert profile_answers(Profile(owner_id=uuid.uuid4(), name="", sheet={})) == {}
    full = profile_answers(Profile(owner_id=uuid.uuid4(), name="Lucia Verdi", sheet={"basics": {"name": "Lucia Verdi"}}))
    assert full["nome"].text == "Lucia" and full["nome"].ref == "profilo.nome" and full["nome"].source == "profilo"


def _adapts(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch, *, mapped_by: str = "regole") -> list[int]:
    """`relearn.adapt` finto: salva una versione nuova con il campo collegato da `mapped_by`."""
    asked: list[int] = []

    def adapt(session: Session, profile: Profile, row: Any, index: int, seen: Any, known: Any) -> relearn.Adapted:
        asked.append(index)
        step = _step("Nome *")
        step.fields[0].mapped_by = mapped_by  # type: ignore[assignment]
        return relearn.Adapted(recipe.save_version(session, row.owner_id, row.ats, row.tenant, [step]))

    monkeypatch.setattr(relearn, "adapt", adapt)
    return asked


def test_a_repaired_recipe_runs_again_once_from_the_start(env: dict[str, Any],
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    asked = _adapts(env, monkeypatch)
    runs = iter([_fails_first, _sends])
    fake.replay_does = lambda **hooks: next(runs)(**hooks)
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "inviata" and asked == [0] and (fake.replays, fake.launched, fake.prepared) == (2, 2, 1)
    fake.replay_does = _fails_first  # fallisce anche la versione riparata: mai una terza corsa
    app = form_run.run_form(db, _app(env, "Altra Ditta"), True, auto=True)
    assert app.status == "serve_intervento" and fake.replays == 4
    assert recipe.current(db, env["recipe"].owner_id, "sito", SITE).status == "da_reimparare"  # type: ignore[union-attr]


def test_fields_linked_by_the_ai_ask_the_capo_before_running_again(env: dict[str, Any],
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    db, fake = env["db"], env["fake"]
    _adapts(env, monkeypatch, mapped_by="llm")
    fake.replay_does = _fails_first
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "serve_intervento" and fake.replays == 1
    assert "«Nome *» come nome" in (app.reason or "") and fake.fills == 0


@pytest.mark.parametrize("does", [_fails_after_commit, _sends])
def test_never_relearns_after_a_started_path_or_a_send(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                       does: Callable[..., ReplayResult]) -> None:
    db, fake = env["db"], env["fake"]
    asked = _adapts(env, monkeypatch)
    fake.replay_does = does
    form_run.run_form(db, _app(env), True, auto=True)
    assert asked == [] and fake.replays == 1


def test_a_captcha_does_not_relearn(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    asked = _adapts(env, monkeypatch)
    env["fake"].replay_does = lambda **_h: ReplayResult(False, 1, "CAPTCHA", "captcha", None)
    form_run.run_form(env["db"], _app(env), True, auto=True)
    assert asked == []


# I5b: la prima ricetta nasce dalla corsa riuscita di `fill_form` (spec §4.3, §5)
ANSWER = "Organizzo magazzini da sei anni"
FIRST = [relearn.Seen(items=[Element("textbox", "Nome *", "text", True), Element("textbox", "Perché noi? *", "textarea",
                                                                                True),
                             Element("button", "Invia", "button", False)],
                      fields=[(FormField("e1", "textbox", "Nome *", True), [Locator(by="label", value="Nome *")]),
                              (FormField("e2", "textbox", "Perché noi? *", True, kind="textarea"),
                               [Locator(by="label", value="Perché noi? *"),
                                Locator(by="text", value=f"Bozza: {ANSWER}")])],  # la risposta scritta, mai salvata
                      buttons=["Invia"], submit="Invia")]


def _fills(status: str, fake: Fake, *, page: bool = True) -> Callable[..., FormResult]:
    """`open_and_fill` finto: vede un passo con «Nome *» e finisce con `status`; «inviata» è il clic fatto, con la
    conferma sulla pagina se `page` (I8)."""
    def fill(*_a: Any, seen: list[Any], known: list[str], **_k: Any) -> FormResult:
        fake.fills += 1
        assert "Lucia" in known  # i valori noti arrivano a chi legge la struttura
        seen.extend(FIRST)
        reason = None if status == "inviata" else "Fermato"
        result = FormResult(status, reason, [], {"Nome *": "Lucia", "Perché noi? *": ANSWER})  # type: ignore[arg-type]
        if status == "inviata":
            result.clicked, result.evidence = True, outcome.Evidence(page=page, request=True, email=None)
        return result
    return fill


def _without_recipe(env: dict[str, Any]) -> None:
    env["db"].exec(delete(recipe.FormRecipe))  # anche le versioni lasciate dai test prima (errore I5-1)
    env["db"].commit()


def test_a_confirmed_send_of_the_capo_saves_the_first_recipe(env: dict[str, Any],
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    _without_recipe(env)
    monkeypatch.setattr(form_run, "open_and_fill", _fills("inviata", env["fake"]))
    assert form_run.run_form(db, _app(env), True, auto=False).status == "inviata"
    row = recipe.current(db, env["profile"].owner_id, "sito", SITE)
    assert row is not None and row.version == 1 and row.status == "nuova"
    step = recipe.steps_of(row)[0]
    assert step.fields[0].canonical == "nome" and step.advance.name == "Invia" and step.commits_on_advance
    dump = json.dumps(row.steps, ensure_ascii=False).casefold()
    assert "lucia" not in dump and ANSWER.casefold() not in dump
    assert [f.canonical for f in step.fields] == ["nome", "Perché noi? *"]


@pytest.mark.parametrize("status", ["pronta", "serve_intervento"])
def test_a_run_without_a_confirmed_send_saves_no_recipe(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                        status: str) -> None:
    _without_recipe(env)
    monkeypatch.setattr(form_run, "open_and_fill", _fills(status, env["fake"]))
    monkeypatch.setattr(form_run, "_keep_approved", lambda *_a: None)  # CV e lettera cifrati: qui niente cassaforte
    form_run.run_form(env["db"], _app(env), status == "serve_intervento", auto=False)
    assert recipe.current(env["db"], env["profile"].owner_id, "sito", SITE) is None


def test_a_click_not_confirmed_by_the_page_saves_no_recipe(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Solo la richiesta d'invio, senza conferma sulla pagina: «in attesa», nessuna prima ricetta (I5b con I8)."""
    _without_recipe(env)
    monkeypatch.setattr(form_run, "open_and_fill", _fills("inviata", env["fake"], page=False))
    assert form_run.run_form(env["db"], _app(env), True, auto=False).status == "inviata"
    assert recipe.current(env["db"], env["profile"].owner_id, "sito", SITE) is None


def test_a_send_never_replaces_the_recipe_already_there(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(form_run, "open_and_fill", _fills("inviata", env["fake"]))
    form_run.run_form(env["db"], _app(env), True, auto=False)
    row = recipe.current(env["db"], env["profile"].owner_id, "sito", SITE)
    assert row is not None and row.id == env["recipe"].id


def test_a_first_recipe_error_keeps_the_send(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    _without_recipe(env)
    monkeypatch.setattr(form_run, "open_and_fill", _fills("inviata", env["fake"]))

    def broken(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("database occupato")

    monkeypatch.setattr(first_recipe, "save_first", broken)
    app = _app(env)
    payload = {"application_id": str(app.id), "submit": True, "url": None, "auto": False}
    assert form_run.run_form_task(payload) == {"status": "inviata"}
