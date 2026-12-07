"""Contratti dell'invio automatico (spec 2026-12-07 §4, §5, §6.1, §6.3, §13): tipi e firme che le tappe I1–I11
riempiono. Finché un pezzo manca, la firma fallisce in modo sicuro: nessun invio, «a mano», «incerto»."""

import inspect
import typing
import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications import channel, gate
from searchjob.applications.forms import mapping, outcome, replay, widgets
from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobContact, JobPosting
from searchjob.models import User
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

def test_a_blocked_verdict_always_says_why() -> None:
    with pytest.raises(ValueError):
        gate.GateVerdict(ok=False)
    assert gate.GateVerdict(ok=False, reasons=("Annuncio scaduto",)).reasons == ("Annuncio scaduto",)


@pytest.mark.parametrize(("verdict", "sends"), [
    (gate.GateVerdict(ok=True), True),
    (gate.GateVerdict(ok=True, needs_confirmation=True), False),  # azienda preferita: decide il capo
    (gate.GateVerdict(ok=False, reasons=("Azienda esclusa",)), False),
    (gate.GateVerdict(ok=False, reasons=("Azienda esclusa",), needs_confirmation=True), False),
])
def test_only_an_ok_verdict_without_confirmation_sends(verdict: gate.GateVerdict, sends: bool) -> None:
    assert gate.may_send(verdict) is sends


def test_pre_with_an_empty_profile_blocks_and_says_why(db: Session) -> None:
    p = _profile(db)
    verdict = gate.pre(db, p, _app(db, p), _shown())
    assert not gate.may_send(verdict)
    assert verdict.reasons and all(isinstance(r, str) and r for r in verdict.reasons)


def test_final_with_an_empty_profile_does_not_click(db: Session) -> None:
    p = _profile(db)
    filled = [gate.Filled(canonical="aperta", text="Mi piace il lavoro di squadra.", source="somiglianza", file=False)]
    for answers in (filled, []):
        reason = gate.final(db, _app(db, p), answers)
        assert isinstance(reason, str) and reason  # un motivo: nessun clic su «Invia»


def test_before_submit_type_matches_final() -> None:
    """`before_submit(filled) -> str | None` (§4.4): il tipo c'è, il cambio di firma nel codice lo fa I1b."""
    assert typing.get_args(gate.BeforeSubmit) == ([list[gate.Filled]], str | None)
    assert list(inspect.signature(gate.final).parameters) == ["session", "app", "filled"]


def test_answer_sources_are_the_same_for_filled_and_resolved() -> None:
    from searchjob.profiles import answers
    assert typing.get_type_hints(gate.Filled)["source"] is answers.AnswerSource
    assert set(answers.AUTO_SOURCES) == {"profilo", "banca", "alias", "lettera"}  # «somiglianza» mai da solo


# --- interruttore (§6.3) ---

def test_required_pieces_are_the_ones_of_the_spec() -> None:
    assert gate.REQUIRED_PIECES == {"gate_final", "provenance", "resolve_exact", "selector_on_filled", "outcome",
                                    "accensione"}
    assert gate.REGISTERED_PIECES == frozenset()  # li registra solo I11
    assert gate.missing_pieces() == gate.REQUIRED_PIECES


def _auto_apply(db: Session, on: bool) -> None:
    row = db.get(AppSettings, 1) or AppSettings(id=1)
    row.auto_apply = on
    db.add(row)
    db.commit()


def test_auto_send_stays_off_while_a_piece_is_missing(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _auto_apply(db, True)
    try:
        assert gate.auto_send_enabled(db) is False  # oggi: nessun pezzo, anche con «Da solo» acceso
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

def test_channel_without_data_is_by_hand() -> None:
    assert channel.choose_channel(JobPosting(), []) == "a_mano"
    assert set(typing.get_args(channel.Channel)) == {"modulo", "email_annuncio", "email_referente", "a_mano"}


def test_channel_never_sends_to_a_contact_while_auto_send_is_off() -> None:
    posting = JobPosting(title="Magazziniere", company="Ditta Finta")
    contacts = [JobContact(job_id=uuid.uuid4(), kind="email", value="mario.rossi@ditta-finta.example")]
    assert channel.choose_channel(posting, contacts) not in {"modulo", "email_referente"}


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

    def before_submit(filled: list[gate.Filled]) -> str | None:
        asked.append(filled)
        return "Il selezionatore ha bloccato la candidatura"

    page = _Page()
    result = replay.replay(page, _Recipe(), {}, {}, before_submit=before_submit)
    assert result.submitted is False and result.reason
    assert result.evidence is None  # nessun clic, nessun segnale
    assert page.calls == []


def test_replay_result_fields_are_the_ones_of_the_spec() -> None:
    assert list(typing.get_type_hints(replay.ReplayResult)) == [
        "submitted", "step", "reason", "evidence", "screenshots", "filled"]
    assert isinstance(_Recipe(), replay.RecipeLike)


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
