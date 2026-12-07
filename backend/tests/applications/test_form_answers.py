"""Aggancio delle risposte ai moduli (spec dell'invio §4.5, §6.1; piano punti c, d): `resolve` e la risposta aperta
dalla lettera (`open_answer`) in compilazione, riesecuzione e piano, con i riferimenti che legge il cancello finale.
Solo dati e provider finti: nessun token."""

import json
from typing import Any

import pytest

from searchjob.ai import runner
from searchjob.applications import gate
from searchjob.applications.forms import replay as replay_mod
from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.recipe import FieldRule, Locator
from searchjob.applications.gate import Filled
from searchjob.profiles import Missing, Resolved
from searchjob.profiles.answers import upsert_answer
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


@pytest.mark.parametrize("auto", [False, True])
def test_an_open_question_is_answered_from_the_saved_letter_and_passes_the_gate(
        env: Any, monkeypatch: pytest.MonkeyPatch, all_pieces: None, auto: bool) -> None:
    """La risposta aperta scritta dalla lettera dell'anteprima arriva al cancello con il suo `ref` e lo supera."""
    _saved_letter(env)
    fake = _ai(env, monkeypatch, {"paragraphs": FROM_LETTER}, OK)
    answer = form_run._answerer(env["db"], env["profile"], env["app"], auto=auto)
    found = answer(QUESTION, "aperta")
    assert isinstance(found, Resolved) and found.source == "lettera" and found.ref.startswith("lettera:")
    assert answer(QUESTION, "aperta") == found and len(fake.calls) == 1  # una volta per corsa, non a ogni passo
    item = Filled("aperta", found.text, found.source, found.ref, label=QUESTION)
    assert gate.final(env["db"], env["app"], [item], auto=auto) is None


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
