"""Aggancio delle risposte ai moduli (spec dell'invio §4.5, §6.1; piano punti c, d): `resolve` e la risposta aperta
dalla lettera (`open_answer`) in compilazione, riesecuzione e piano, con i riferimenti che legge il cancello finale.
Solo dati e provider finti: nessun token."""

import contextlib
import json
import tempfile
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import select

from searchjob.ai import runner
from searchjob.applications import gate
from searchjob.applications.forms import replay as replay_mod
from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.agent import FormResult
from searchjob.applications.forms.fields import FormField
from searchjob.applications.forms.recipe import FieldRule, Locator, RecipeStep
from searchjob.applications.gate import Filled
from searchjob.profiles import Missing, Resolved
from searchjob.profiles.answers import Answer, upsert_answer
from tests.applications import test_gate_final as _gate
from tests.fakes.fake_provider import FakeProvider

env, all_pieces, OK, _saved_letter = _gate.env, _gate.all_pieces, _gate.OK, _gate._saved_letter  # fixture condivise
QUESTION = "Perché vuoi lavorare con noi?"
FROM_LETTER = ["Il vostro magazzino mi interessa.", "Lavoro come magazziniere presso Ditta Finta Srl."]


def _ai(env: Any, monkeypatch: pytest.MonkeyPatch, *answers: dict) -> FakeProvider:
    from searchjob.ai.models import ProviderConnection

    env["db"].add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    env["db"].commit()
    fake = FakeProvider([json.dumps(a, ensure_ascii=False) for a in answers])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_an_open_question_is_answered_from_the_saved_letter_and_passes_the_gate(
        env: Any, monkeypatch: pytest.MonkeyPatch, all_pieces: None) -> None:
    """In «Da solo» la risposta aperta scritta dalla lettera dell'anteprima arriva al cancello con il suo `ref` e lo
    supera."""
    _saved_letter(env)
    fake = _ai(env, monkeypatch, {"paragraphs": FROM_LETTER}, OK)
    answer = form_run._answerer(env["db"], env["profile"], env["app"], auto=True)
    found = answer(QUESTION, "aperta")
    assert isinstance(found, Resolved) and found.source == "lettera" and found.ref.startswith("lettera:")
    assert answer(QUESTION, "aperta") == found and len(fake.calls) == 1  # una volta per corsa, non a ogni passo
    item = Filled("aperta", found.text, found.source, found.ref, label=QUESTION)
    assert gate.final(env["db"], env["app"], [item], auto=True) is None


def test_with_the_boss_confirming_an_open_question_stays_to_the_boss(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Invio confermato dal capo: parte solo ciò che il capo ha visto (CV e lettera dell'anteprima). Una risposta
    scritta dal Copywriter dopo la conferma non l'ha vista nessuno: la domanda resta al capo, nessuna chiamata AI."""
    _saved_letter(env)
    fake = _ai(env, monkeypatch, {"paragraphs": FROM_LETTER})
    found = form_run._answerer(env["db"], env["profile"], env["app"], auto=False)(QUESTION, "aperta")
    assert isinstance(found, Missing) and fake.calls == []


@pytest.fixture()
def no_browser(env: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """`_run_form` senza Chromium: file finti, browser e pagina finti."""

    def fake_files(*_a: Any) -> dict[str, str]:
        folder = Path(tempfile.mkdtemp(dir=tmp_path))
        (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
        return {"cv": str(folder / "CV.pdf")}

    class _Browser:
        def close(self) -> None: ...

    class _Page:
        def set_default_timeout(self, ms: int) -> None: ...

    monkeypatch.setattr(form_run, "prepare_files", fake_files)
    monkeypatch.setattr("playwright.sync_api.sync_playwright", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(form_run, "launch_chromium", lambda p: _Browser())
    monkeypatch.setattr(form_run, "new_page", lambda browser: _Page())


def test_auto_run_writes_the_open_answer_in_the_automatic_budget_and_queues_a_missing_one(
        env: Any, monkeypatch: pytest.MonkeyPatch, no_browser: None) -> None:
    """`_run_form` in «Da solo»: il Copywriter si chiama dentro `automatic()` (tetto automatico) e una risposta che non
    supera la fedeltà lascia la domanda in coda nella banca risposte, mai inventata."""
    _saved_letter(env)
    in_budget: list[bool] = []

    def spy(session: Any, profile: Any, question: str, letter: list[str]) -> Missing:
        in_budget.append(runner._automatic.get())
        return Missing(question=question)

    def fill(page: Any, url: str, builder: Any, **_k: Any) -> FormResult:
        plan = builder([FormField(ref="q1", role="textbox", label=QUESTION, required=True, kind="textarea")])
        return FormResult("serve_intervento", f"Domanda senza risposta: {plan.open[0].label}")

    monkeypatch.setattr(form_run, "open_answer", spy)
    monkeypatch.setattr(form_run, "open_and_fill", fill)
    app = form_run._run_form(env["db"], env["app"], True, "https://ats.example/1", auto=True)
    assert in_budget == [True] and app.status == "serve_intervento"
    queued = env["db"].exec(select(Answer).where(Answer.profile_id == env["profile"].id, Answer.pending)).all()
    assert [a.question for a in queued] == [QUESTION]


def test_an_open_answer_with_facts_beyond_the_letter_is_missing(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _saved_letter(env)
    _ai(env, monkeypatch, {"paragraphs": [*FROM_LETTER, "Parlo tedesco."]})
    found = form_run._answerer(env["db"], env["profile"], env["app"], auto=True)(QUESTION, "aperta")
    assert isinstance(found, Missing)


def test_without_a_saved_form_letter_nothing_is_written(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _ai(env, monkeypatch, {"paragraphs": FROM_LETTER})
    found = form_run._answerer(env["db"], env["profile"], env["app"], auto=True)(QUESTION, "aperta")
    assert isinstance(found, Missing) and fake.calls == []


def test_an_answer_of_the_bank_comes_before_the_letter(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _saved_letter(env)
    fake = _ai(env, monkeypatch, {"paragraphs": FROM_LETTER})
    saved = upsert_answer(env["db"], env["profile"].id, QUESTION, "Mi piace il lavoro di squadra.")
    found = form_run._answerer(env["db"], env["profile"], env["app"], auto=True)(QUESTION, "aperta")
    assert found == Resolved("Mi piace il lavoro di squadra.", "banca", f"answer:{saved.id}") and fake.calls == []


def test_the_ai_down_leaves_the_question_to_the_boss(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _saved_letter(env)

    def down(*_a: Any, **_k: Any) -> dict:
        raise runner.AllModelsFailed(["nessun modello"])

    monkeypatch.setattr("searchjob.applications.letter.run_role", down)
    found = form_run._answerer(env["db"], env["profile"], env["app"], auto=True)(QUESTION, "aperta")
    assert isinstance(found, Missing)


def _rule(canonical: str, name: str, kind: str) -> FieldRule:
    return FieldRule(canonical=canonical, role="textbox", name=name, kind=kind, required=True,
                     locators=[Locator(by="label", value=name)], mapped_by="regole")


@pytest.mark.parametrize(("canonical", "name", "kind", "asked"), [
    ("disponibilita", "Quando puoi iniziare?", "text", ("Quando puoi iniziare?", "disponibilita")),
    (QUESTION, QUESTION, "textarea", (QUESTION, "aperta")),
    ("Hai la patente B?", "Hai la patente B?", "select", ("Hai la patente B?", "patente")),
])
def test_replay_asks_with_the_question_and_its_canonical_kind(canonical: str, name: str, kind: str,
                                                              asked: tuple[str, str]) -> None:
    """La riesecuzione chiede la risposta con la domanda del modulo e il tipo canonico di `classify`, come `resolve`
    si aspetta; mai il tipo del widget («text», «select»)."""
    calls: list[tuple[str, str]] = []

    def answer(question: str, k: str) -> Resolved | Missing:
        calls.append((question, k))
        return Resolved("Sì", "banca", "answer:1")

    got = replay_mod._value(_rule(canonical, name, kind), {}, {}, answer)
    assert calls == [asked] and got is not None and got[1].ref == "answer:1"


@pytest.mark.parametrize(("canonical", "name", "required", "queued"), [
    (QUESTION, QUESTION, True, QUESTION),  # domanda della banca: in coda per il capo
    ("disponibilita", "Quando puoi iniziare?", True, "Quando puoi iniziare?"),
    ("nome", "Nome *", True, None),  # campo del profilo: si completa il profilo, non la banca
    ("disponibilita", "Stato civile e disponibilità", True, None),  # dato riservato: mai nella banca
    (QUESTION, QUESTION, False, "facoltativa"),  # facoltativa: nessuna fermata
])
def test_replay_stops_on_a_missing_answer_and_names_the_question_to_queue(canonical: str, name: str, required: bool,
                                                                         queued: str | None) -> None:
    """Una domanda senza risposta ferma la riesecuzione prima di toccare la pagina e dice quale domanda mettere in
    coda nella banca risposte, come fa `_builder` nella compilazione senza ricetta (§4.5)."""
    rule = _rule(canonical, name, "textarea").model_copy(update={"required": required})
    step = RecipeStep(fields=[rule], advance=Locator(by="role", value="button", name="Invia"), end_signal="",
                      fp_strict="x", fp_seq=[])
    filled: list[Filled] = []
    stopped = replay_mod._fill_step(None, step, {}, {}, {}, lambda q, k: Missing(question=q), filled, float("inf"))
    if queued == "facoltativa":
        assert stopped is None and filled == []
        return
    assert stopped is not None and stopped[1] == "domanda_senza_risposta" and stopped[2] == queued


def test_a_reserved_question_in_the_replay_is_left_to_the_boss_and_never_asked() -> None:
    """Una domanda riservata salvata come testo nella ricetta («Hai una disabilità?») si ferma come dato sensibile,
    prima di chiedere la risposta: nessuna coda nella banca, nessuna promessa di ripartire con una risposta."""
    rule = _rule("Hai una disabilità?", "Hai una disabilità?", "textarea")
    step = RecipeStep(fields=[rule], advance=Locator(by="role", value="button", name="Invia"), end_signal="",
                      fp_strict="x", fp_seq=[])
    asked: list[str] = []
    stopped = replay_mod._fill_step(None, step, {}, {}, {}, lambda q, k: asked.append(q) or Missing(question=q), [],
                                    float("inf"))
    assert stopped is not None and stopped.unanswered is None and "Hai una disabilità?" in stopped.reason
    assert asked == []
