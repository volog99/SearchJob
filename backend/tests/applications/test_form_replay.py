"""Riesecuzione di un modulo da una ricetta (spec invio automatico §4.4, §13 «Mai due invii») su una pagina finta con
Chromium vero: nessun sito reale, nessun invio."""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest

from searchjob.applications.forms import locators, relearn
from searchjob.applications.forms.drift import Element, elements, entry, fingerprint
from searchjob.applications.forms.outcome import verdict
from searchjob.applications.forms.recipe import FieldRule, Locator, RecipeStep
from searchjob.applications.forms.replay import replay
from searchjob.applications.forms.snapshot import read_fields
from searchjob.applications.gate import Filled
from searchjob.applications.stops import Block
from searchjob.profiles import Missing, Resolved

pytestmark = pytest.mark.browser

CANON = {"Nome *": "nome", "Email *": "email", "Motivazione *": "Motivazione"}
VALUES = {"nome": Resolved("Lucia", "profilo", "profilo.nome"),
          "email": Resolved("lucia.verdi@example.com", "profilo", "profilo.email")}


@dataclass
class _Recipe:
    steps: list[dict[str, Any]]
    ats: str = "sito"
    tenant: str = "127.0.0.1"
    version: int = 1


@dataclass
class _Calls:
    advances: list[tuple[int, bool]] = field(default_factory=list)
    asked: list[list[Filled]] = field(default_factory=list)
    block: Block | None = None
    checked: list[list[Filled]] = field(default_factory=list)
    advance_block: Block | None = None

    def on_advance(self, index: int, commits: bool) -> None:
        self.advances.append((index, commits))

    def before_advance(self, filled: list[Filled]) -> Block | None:
        self.checked.append(filled)
        return self.advance_block

    def before_submit(self, filled: list[Filled]) -> Block | None:
        self.asked.append(filled)
        return self.block


def _answer(question: str, kind: str) -> Resolved | Missing:  # noqa: ARG001
    return Resolved("Mi piace la logistica.", "banca", "risposta-1") if question == "Motivazione" else Missing(question)


def _learn(page: Any, advance: str, end_signal: str) -> RecipeStep:
    snap = read_fields(page)
    fp_strict, fp_seq = fingerprint(elements(snap))
    rules = [FieldRule(key=entry(Element(f.role, f.label, f.kind, f.required)), canonical=CANON[f.label], role=f.role,
                       name=f.label, kind=f.kind, required=f.required, locators=locators.locators_for(page, f),
                       mapped_by="regole") for f in snap.fields]
    return RecipeStep(fields=rules, advance=Locator(by="role", value="button", name=advance), end_signal=end_signal,
                      fp_strict=fp_strict, fp_seq=fp_seq)


@pytest.fixture()
def page(browser: Any) -> Iterator[Any]:
    p = browser.new_page()
    yield p
    p.close()


@pytest.fixture()
def steps(page: Any, server: str) -> list[RecipeStep]:
    page.goto(f"{server}/replay.html")
    first = _learn(page, "Avanti", "Passo 2")
    page.get_by_label("Nome *").fill("Marco")
    page.get_by_label("Email *").fill("marco.neri@example.com")
    page.get_by_role("button", name="Avanti").click()
    page.get_by_text("Passo 2").wait_for()
    return [first, _learn(page, "Invia candidatura", "")]


def _run(page: Any, server: str, steps: list[RecipeStep], calls: _Calls, query: str = "", *,
         values: dict[str, Resolved] | None = None, recipe: _Recipe | None = None) -> Any:
    page.goto(f"{server}/replay.html{query}")
    return replay(page, recipe or _Recipe([s.model_dump() for s in steps]), VALUES if values is None else values, {},
                  before_submit=calls.before_submit, answer=_answer, on_advance=calls.on_advance,
                  before_advance=calls.before_advance)


def test_a_committing_next_asks_the_gate_first_and_a_no_stays_on_the_step(page: Any, server: str,
                                                                          steps: list[RecipeStep]) -> None:
    calls = _Calls(advance_block=Block(code="selezionatore", reason="Il selezionatore ha bloccato la candidatura"))
    result = _run(page, server, steps, calls)
    assert not result.submitted and result.step == 1 and result.code == "selezionatore"
    assert calls.advances == [] and calls.asked == []  # nessun «Avanti», nessun segno, nessun invio
    assert [(f.canonical, f.ref) for f in calls.checked[0]] == [("nome", "profilo.nome"), ("email", "profilo.email")]
    assert not page.get_by_text("Passo 2").is_visible() and page.evaluate("window.__invii") == 0


def test_a_free_next_does_not_ask_the_gate(page: Any, server: str, steps: list[RecipeStep]) -> None:
    calls = _Calls()
    free = [steps[0].model_copy(update={"commits_on_advance": False}), steps[1]]
    assert _run(page, server, free, calls).submitted
    assert calls.checked == [] and calls.advances == [(0, False)]


def test_replay_fills_every_step_and_clicks_submit_once(page: Any, server: str, steps: list[RecipeStep]) -> None:
    calls = _Calls()
    result = _run(page, server, steps, calls)
    assert result.submitted and result.code is None and result.step == 2, result.reason
    assert result.evidence is not None and result.evidence.page  # «Grazie…» nuovo nella pagina
    assert calls.advances == [(0, True)]  # ricetta nuova: l'«Avanti» può aver registrato la candidatura
    assert len(calls.checked) == 1  # il cancello prima di quell'«Avanti»
    assert [(f.canonical, f.source, f.ref) for f in calls.asked[0]] == [
        ("nome", "profilo", "profilo.nome"), ("email", "profilo", "profilo.email"),
        ("Motivazione", "banca", "risposta-1")]
    assert page.evaluate("window.__invii") == 1
    assert result.screenshots


def test_no_click_when_before_submit_says_no(page: Any, server: str, steps: list[RecipeStep]) -> None:
    calls = _Calls(block=Block(code="selezionatore", reason="Il selezionatore ha bloccato la candidatura"))
    result = _run(page, server, steps, calls)
    assert not result.submitted and result.code == "selezionatore"
    assert page.evaluate("window.__invii") == 0


def test_validation_error_after_the_click_never_clicks_again(page: Any, server: str, steps: list[RecipeStep]) -> None:
    result = _run(page, server, steps, _Calls(), "?errore=1")
    assert result.submitted and result.evidence is not None and not result.evidence.page  # nessuna conferma
    assert not result.evidence.request and verdict(result.evidence) == "incerto"
    assert page.evaluate("window.__invii") == 1  # un solo clic, anche se il sito dà errore


def test_page_and_request_after_the_click_confirm(page: Any, server: str, steps: list[RecipeStep]) -> None:
    """La POST d'invio (201) e il «Grazie» nuovo: due segnali, confermata. La POST «salva» del primo «Avanti»
    (501) non conta: è nata prima del clic su «Invia»."""
    result = _run(page, server, steps, _Calls())
    assert result.evidence is not None and result.evidence.page and result.evidence.request
    assert verdict(result.evidence) == "confermata"


def test_a_challenge_after_the_click_stops_as_clicked(page: Any, server: str, steps: list[RecipeStep]) -> None:
    result = _run(page, server, steps, _Calls(), "?sfida=1")
    assert result.submitted and result.code == "captcha" and "CAPTCHA" in (result.reason or "")
    assert page.evaluate("window.__invii") == 1


def test_a_changed_step_after_a_committing_advance_stops_without_submitting(page: Any, server: str,
                                                                             steps: list[RecipeStep]) -> None:
    calls = _Calls()
    result = _run(page, server, steps, calls, "?rotto=1")
    assert not result.submitted and result.step == 2 and result.code == "altro" and "cambiato" in (result.reason or "")
    assert calls.advances == [(0, True)] and calls.asked == []  # il passo 1 è già stato superato: lo vede chi chiama
    assert page.evaluate("window.__invii") == 0


def test_a_changed_first_step_touches_nothing(page: Any, server: str, steps: list[RecipeStep]) -> None:
    calls = _Calls()
    other = steps[0].model_copy(update={"fp_strict": "diverso"})
    result = _run(page, server, [other, steps[1]], calls)
    assert not result.submitted and result.step == 1 and calls.advances == []
    assert page.get_by_label("Nome *").input_value() == ""


def test_empty_profile_stops_with_a_question_and_fills_nothing(page: Any, server: str, steps: list[RecipeStep]) -> None:
    calls = _Calls()
    result = _run(page, server, steps, calls, values={})
    assert not result.submitted and result.code == "domanda_senza_risposta" and "Nome" in (result.reason or "")
    assert calls.advances == [] and result.filled == []


def test_a_sensitive_field_is_never_filled(page: Any, server: str, steps: list[RecipeStep]) -> None:
    rule = steps[0].fields[0].model_copy(update={"canonical": "identita"})
    first = steps[0].model_copy(update={"fields": [rule, *steps[0].fields[1:]]})
    result = _run(page, server, [first, steps[1]], _Calls())
    assert not result.submitted and result.code == "documento_identita"
    assert page.get_by_label("Nome *").input_value() == ""


def test_a_broken_locator_is_found_again_by_the_fingerprint_key(page: Any, server: str,
                                                                steps: list[RecipeStep]) -> None:
    broken = [Locator(by="css", value="#non-esiste")]
    rule = steps[0].fields[0].model_copy(update={"locators": broken})
    first = steps[0].model_copy(update={"fields": [rule, *steps[0].fields[1:]]})
    assert _run(page, server, [first, steps[1]], _Calls()).submitted
    gone = rule.model_copy(update={"key": "textbox|altro|text|1"})
    first = steps[0].model_copy(update={"fields": [gone, *steps[0].fields[1:]]})
    result = _run(page, server, [first, steps[1]], _Calls())
    assert not result.submitted and "non trovato" in (result.reason or "")


def test_captcha_stops_before_touching_the_form(page: Any, server: str, steps: list[RecipeStep]) -> None:
    page.goto(f"{server}/captcha.html")
    calls = _Calls()
    result = replay(page, _Recipe([s.model_dump() for s in steps]), VALUES, {}, before_submit=calls.before_submit,
                    answer=_answer, on_advance=calls.on_advance)
    assert result.code == "captcha" and not result.submitted and calls.advances == []


class _NoBase:
    """Sessione finta: nessuna ricetta di base."""

    def exec(self, _query: Any) -> Any:
        return type("R", (), {"first": lambda self: None})()


def test_a_renamed_question_is_relearned_and_the_new_version_submits(page: Any, server: str,
                                                                      steps: list[RecipeStep]) -> None:
    """Deriva al passo 2: dalla struttura vista prima di compilare nasce il passo nuovo, senza AI (è una domanda)."""
    seen: dict[int, relearn.Seen] = {}
    known = [v.text for v in VALUES.values()]
    calls = _Calls()
    row: Any = _Recipe([s.model_dump() for s in steps])
    row.owner_id = uuid.uuid4()
    page.goto(f"{server}/replay.html?rotto=1")
    broken = replay(page, row, VALUES, {}, before_submit=calls.before_submit, answer=_answer,
                    on_step=lambda i, snap: seen.__setitem__(i, relearn.capture(page, snap, known)))
    assert not broken.submitted and broken.step == 2 and sorted(seen) == [0, 1]
    new = relearn._step(_NoBase(), None, row, steps[1], seen[1], known, last=True)  # type: ignore[arg-type]
    assert new is not None and new.fields[0].canonical == "Perché proprio noi? *"
    page.goto(f"{server}/replay.html?rotto=1")
    done = replay(page, _Recipe([steps[0].model_dump(), new.model_dump()]), VALUES, {},
                  before_submit=calls.before_submit,
                  answer=lambda q, k: Resolved("Mi piace la logistica.", "banca", "risposta-1"))
    assert done.submitted and page.evaluate("window.__invii") == 1
