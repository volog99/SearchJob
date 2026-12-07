"""Riesecuzione di un modulo da una ricetta salvata (spec 2026-12-07 §4.4).

Contratto (tappa C0): la logica arriva in I4b, la ricetta vera (`forms/recipe.py`) in I4a. Fino ad allora
`replay` non apre e non tocca la pagina, non chiama `before_submit` e non invia.

`values`: nome canonico → `Resolved`, con la provenienza (diventa `Filled.source` e `Filled.ref`); `files`: nome
canonico (`cv`, `lettera`) → percorso del file."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from searchjob.applications.forms.outcome import Evidence
from searchjob.applications.gate import BeforeSubmit, Filled
from searchjob.applications.stops import StopCode
from searchjob.profiles import Missing, Resolved

# `answer(question, kind)`: la risposta a una domanda del modulo, anche scoperta compilando; di solito
# `profiles.resolve` con la sessione, il profilo e `auto` già legati. `Missing` ferma il passo e chiede al capo.
AnswerFn = Callable[[str, str], Resolved | Missing]


@runtime_checkable
class RecipeLike(Protocol):
    """Quanto serve a `replay` della ricetta di I4a (`FormRecipe`): chiave, versione, passi."""

    @property
    def ats(self) -> str: ...

    @property
    def tenant(self) -> str: ...

    @property
    def version(self) -> int: ...

    @property
    def steps(self) -> Sequence[Any]: ...


@dataclass
class ReplayResult:
    submitted: bool  # clic su «Invia» avvenuto; lo stato finale lo dà solo `outcome.verdict`
    step: int  # ultimo passo raggiunto
    reason: str | None  # perché si è fermato, per il capo
    code: StopCode | None  # codice della fermata per «Andamento»; None = non si è fermato
    evidence: Evidence | None
    screenshots: list[bytes] = field(default_factory=list)
    filled: list[Filled] = field(default_factory=list)


def replay(page: Any, recipe: RecipeLike, values: Mapping[str, Resolved], files: Mapping[str, str], *,  # noqa: ARG001
           before_submit: BeforeSubmit, answer: AnswerFn) -> ReplayResult:  # noqa: ARG001 - contratto C0
    return ReplayResult(submitted=False, step=0, evidence=None, code="altro",
                        reason="Compilazione automatica del modulo non ancora disponibile: completalo tu")
