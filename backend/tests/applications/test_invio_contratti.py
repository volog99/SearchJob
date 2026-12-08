"""Contratti dell'invio automatico (spec 2026-12-07 §4, §5, §6.1, §6.3, §13): tipi e firme che le tappe I1–I11
riempiono. Finché un pezzo manca, la firma fallisce in modo sicuro: nessun invio, «a mano», «incerto»."""

import inspect
import typing
import uuid
from collections.abc import Mapping

import pytest
from sqlmodel import Session, select

from searchjob.applications import channel, gate
from searchjob.applications.forms import mapping, outcome, replay, widgets
from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.applications.stops import STOP_CODES, Block
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobContact, JobPosting
from searchjob.models import User
from searchjob.profiles import Missing, Resolved
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings


def _profile(db: Session) -> Profile:
    """Profilo vuoto: nessun campo è obbligatorio, e un valore vuoto non rompe nulla."""
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Contratti {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _app(db: Session, p: Profile) -> Application:
    job = Job(profile_id=p.id, status="pronto", data={"title": "Magazziniere", "company": "Ditta Finta"})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id, channel="email", status="preparazione")
    db.add(app)
    db.commit()
    return app


def _shown() -> Preview:
    return Preview(id=uuid.uuid4(), channel="email", recipient="hr@ditta-finta.example", subject="Candidatura",
                   body="Gentili responsabili, …", attachments=[])


# --- cancello (§6.1) ---

def test_a_blocked_verdict_always_says_why_and_has_a_code() -> None:
    with pytest.raises(ValueError):
        gate.GateVerdict(ok=False, code="truffa")  # senza motivo
    with pytest.raises(ValueError):
        gate.GateVerdict(ok=False, reasons=("Annuncio scaduto",))  # senza codice
    with pytest.raises(ValueError):
        gate.GateVerdict(ok=True, needs_confirmation=True)  # conferma senza codice
    v = gate.GateVerdict(ok=False, reasons=("Annuncio scaduto",), code="annuncio_sparito")
    assert (v.reasons, v.code) == (("Annuncio scaduto",), "annuncio_sparito")


@pytest.mark.parametrize(("verdict", "sends"), [
    (gate.GateVerdict(ok=True), True),
    (gate.GateVerdict(ok=True, needs_confirmation=True, code="azienda_preferita"), False),  # decide il capo
    (gate.GateVerdict(ok=False, reasons=("Azienda esclusa",), code="azienda_esclusa"), False),
    (gate.GateVerdict(ok=False, reasons=("Azienda esclusa",), code="azienda_esclusa", needs_confirmation=True), False),
])
def test_only_an_ok_verdict_without_confirmation_sends(verdict: gate.GateVerdict, sends: bool) -> None:
    assert gate.may_send(verdict) is sends


def test_pre_with_an_empty_profile_blocks_and_says_why(db: Session) -> None:
    p = _profile(db)
    verdict = gate.pre(db, p, _app(db, p), _shown())
    assert not gate.may_send(verdict)
    assert verdict.reasons and all(isinstance(r, str) and r for r in verdict.reasons)
    assert verdict.code in STOP_CODES


def test_final_with_an_empty_profile_does_not_click(db: Session) -> None:
    p = _profile(db)
    filled = [gate.Filled(canonical="aperta", text="Mi piace il lavoro di squadra.", source="somiglianza",
                          ref="", file=False)]
    for answers, auto in ((filled, True), (filled, False), ([], True)):
        block = gate.final(db, _app(db, p), answers, auto=auto)
        assert isinstance(block, Block) and block.reason and block.code in STOP_CODES  # nessun clic su «Invia»


def test_final_lets_a_profile_with_data_through_the_empty_profile_rule(db: Session) -> None:
    """Falso positivo della regola del profilo vuoto: una scheda con dati non è vuota (spazi e liste vuote sì)."""
    p = _profile(db)
    p.sheet = {"basics": {"name": "Lucia Verdi", "email": " "}, "work": []}
    db.add(p)
    db.commit()
    _auto_apply(db, True)  # acceso: la regola del profilo vuoto è l'unica che può fermare
    try:
        block = gate.final(db, _app(db, p), [], auto=True)
        assert block is None or block.reason != gate.EMPTY_PROFILE
        p.sheet = {"basics": {"name": "  ", "email": ""}, "work": [], "skills": [{"name": ""}]}
        db.add(p)
        db.commit()
        block = gate.final(db, _app(db, p), [], auto=True)
        assert block is not None and block.reason == gate.EMPTY_PROFILE and block.code in STOP_CODES
    finally:
        _auto_apply(db, False)


def test_block_needs_a_known_code_and_a_reason() -> None:
    assert Block(code="azienda_preferita", reason="Azienda preferita: serve la tua conferma").code == "azienda_preferita"
    for code, reason in (("boh", "motivo"), ("captcha", "")):
        with pytest.raises(ValueError):
            Block(code=code, reason=reason)  # type: ignore[arg-type]


def test_before_submit_type_matches_final() -> None:
    """`before_submit(filled) -> Block | None` (§4.4): il tipo c'è, il cambio di firma nel codice lo fa I1b."""
    assert typing.get_args(gate.BeforeSubmit) == ([list[gate.Filled]], Block | None)
    params = inspect.signature(gate.final).parameters
    assert list(params) == ["session", "app", "filled", "auto"]
    assert params["auto"].kind is inspect.Parameter.KEYWORD_ONLY and params["auto"].default is inspect.Parameter.empty


def test_answer_sources_are_the_same_for_filled_and_resolved() -> None:
    from searchjob.profiles import answers
    hints = typing.get_type_hints(gate.Filled)
    assert hints["source"] is answers.AnswerSource and hints["ref"] is str
    assert set(answers.AUTO_SOURCES) == {"profilo", "banca", "alias", "lettera"}  # «somiglianza» mai da solo


# --- interruttore (§6.3) ---

def test_required_pieces_are_the_ones_of_the_spec() -> None:
    assert gate.REQUIRED_PIECES == {"gate_final", "provenance", "resolve_exact", "selector_on_filled", "outcome",
                                    "preferite", "accensione"}  # «preferite»: aziende preferite (§6.6, I1c)
    assert gate.REGISTERED_PIECES == gate.REQUIRED_PIECES  # I11 li registra tutti, compresa l'accensione
    assert gate.missing_pieces() == frozenset()


def _auto_apply(db: Session, on: bool) -> None:
    row = db.get(AppSettings, 1) or AppSettings(id=1)
    row.auto_apply = on
    db.add(row)
    db.commit()


def test_auto_send_stays_off_while_a_piece_is_missing(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _auto_apply(db, True)
    try:
        assert gate.auto_send_enabled(db) is True  # dopo I11: tutti i pezzi e «Da solo» acceso
        monkeypatch.setattr(gate, "REGISTERED_PIECES", frozenset())
        assert gate.auto_send_enabled(db) is False  # nessun pezzo, anche con «Da solo» acceso
        monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES - {"accensione"})
        assert gate.auto_send_enabled(db) is False  # tutti tranne l'accensione (§6.3, test di I8)
        monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
        assert gate.auto_send_enabled(db) is True
        _auto_apply(db, False)
        assert gate.auto_send_enabled(db) is False  # tutti i pezzi, ma il capo non ha acceso «Da solo»
    finally:
        _auto_apply(db, False)


def test_default_limits_are_the_ones_of_the_spec() -> None:
    assert gate.DEFAULT_LIMITS == gate.SendLimits(min_vote=8, daily_cap=3, per_site_gap_min=20,
                                                  company_wait_days=30, hours=(8, 19))


# --- canale (§4.2) ---

def test_channel_without_data_is_by_hand(db: Session) -> None:
    for auto in (True, False):
        assert channel.choose_channel(db, JobPosting(), [], auto=auto) == "a_mano"
    assert set(typing.get_args(channel.Channel)) == {"modulo", "email_annuncio", "email_referente", "a_mano"}


@pytest.mark.parametrize("off", ["piece_missing", "switch_off"])
def test_channel_never_sends_by_itself_while_auto_send_is_off(db: Session, monkeypatch: pytest.MonkeyPatch,
                                                              off: str) -> None:
    if off == "piece_missing":  # «Da solo» acceso, ma un pezzo manca: l'interruttore resta spento
        monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES - {"accensione"})
    _auto_apply(db, off == "piece_missing")  # tutti i pezzi, ma il capo non ha acceso «Da solo» (di serie)
    try:
        assert gate.auto_send_enabled(db) is False
        posting = JobPosting(title="Magazziniere", company="Ditta Finta", apply_channel="form",
                             apply_url="https://lavora.ditta-finta.example/candidati")
        contacts = [JobContact(job_id=uuid.uuid4(), kind="email", value="mario.rossi@ditta-finta.example")]
        assert channel.choose_channel(db, posting, contacts, auto=True) not in {"modulo", "email_referente"}
    finally:
        _auto_apply(db, False)


# --- esito (§4.6) ---

@pytest.mark.parametrize("evidence", [
    outcome.Evidence(page=False, request=False, email=None),
    outcome.Evidence(page=False, request=False, email=False),
])
def test_no_signal_is_uncertain(evidence: outcome.Evidence) -> None:
    assert outcome.verdict(evidence) == "incerto"  # mai «confermata» dal solo clic


@pytest.mark.parametrize("evidence", [
    outcome.Evidence(page=True, request=False, email=None),
    outcome.Evidence(page=False, request=True, email=None),
])
def test_one_signal_is_never_confirmed(evidence: outcome.Evidence) -> None:
    assert outcome.verdict(evidence) in typing.get_args(outcome.Verdict)
    assert outcome.verdict(evidence) != "confermata"


# --- esecutore (§4.4) ---

class _Recipe:
    ats, tenant, version = "greenhouse", "ditta-finta", 1
    steps: list[object] = []


class _Page:
    """Pagina finta: registra ogni uso. L'esecutore senza ricetta valida non tocca nulla."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattr__(self, name: str) -> object:
        self.calls.append(name)
        raise AssertionError(f"pagina usata: {name}")


def test_replay_never_submits_when_before_submit_says_no() -> None:
    asked: list[list[gate.Filled]] = []

    def before_submit(filled: list[gate.Filled]) -> Block | None:
        asked.append(filled)
        return Block(code="selezionatore", reason="Il selezionatore ha bloccato la candidatura")

    def answer(question: str, kind: str) -> Resolved | Missing:  # noqa: ARG001
        return Missing(question=question)  # profilo vuoto: nessuna risposta

    page = _Page()
    result = replay.replay(page, _Recipe(), {}, {}, before_submit=before_submit, answer=answer)
    assert result.submitted is False and result.reason and result.code in STOP_CODES
    assert result.evidence is None  # nessun clic, nessun segnale
    assert page.calls == []


def test_replay_result_fields_are_the_ones_of_the_spec() -> None:
    assert list(typing.get_type_hints(replay.ReplayResult)) == [
        "submitted", "step", "reason", "code", "evidence", "screenshots", "filled", "unanswered"]
    assert isinstance(_Recipe(), replay.RecipeLike)
    assert typing.get_args(replay.AnswerFn) == ([str, str], Resolved | Missing)
    assert inspect.signature(replay.replay).parameters["answer"].kind is inspect.Parameter.KEYWORD_ONLY
    assert typing.get_type_hints(replay.replay)["values"] == Mapping[str, Resolved]  # con la provenienza


# --- widget (§5) ---

def test_unknown_option_is_not_guessed() -> None:
    assert widgets.match_option([], "Sì") is None
    assert widgets.match_option(["Lombardia", "Piemonte"], "") is None


@pytest.mark.parametrize("kind", typing.get_args(widgets.WidgetKind))
def test_widget_that_cannot_fill_hands_over_to_the_boss(kind: str) -> None:
    result = widgets.fill_widget(_Page(), kind, "", options=[])  # type: ignore[arg-type]
    assert result.ok is False and result.reason  # «a mano»: passa al capo, mai un valore inventato


def test_mapper_output_schema_only_allows_known_fields() -> None:
    import jsonschema  # type: ignore[import-untyped]

    from searchjob.applications.forms.fields import KINDS
    schema = mapping.MAPPER_OUTPUT_SCHEMA
    good = {"fields": [{"index": 0, "canonical": "email"}, {"index": 1, "canonical": None}]}  # None: resta domanda
    jsonschema.validate(good, schema)
    for bad in ({"fields": [{"index": 0, "canonical": "mario.rossi@ditta-finta.example"}]},
                {"fields": [{"index": 0, "canonical": "email", "value": "mario.rossi@ditta-finta.example"}]},
                {"fields": [{"canonical": "email"}]}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, schema)
    assert set(schema["properties"]["fields"]["items"]["properties"]["canonical"]["enum"]) == {*KINDS, None}
