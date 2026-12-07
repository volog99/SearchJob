"""Riesecuzione di un modulo da una ricetta salvata (spec 2026-12-07 §4.4).

Contratto (tappa C0): la logica arriva in I4b, la ricetta vera (`forms/recipe.py`) in I4a. Fino ad allora
`replay` non apre e non tocca la pagina, non chiama `before_submit` e non invia."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from searchjob.applications.forms.outcome import Evidence
from searchjob.applications.gate import BeforeSubmit, Filled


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
    evidence: Evidence | None
    screenshots: list[bytes] = field(default_factory=list)
    filled: list[Filled] = field(default_factory=list)


def replay(page: Any, recipe: RecipeLike, values: Mapping[str, str], files: Mapping[str, str], *,  # noqa: ARG001
           before_submit: BeforeSubmit) -> ReplayResult:  # noqa: ARG001 - firma del contratto C0
    return ReplayResult(submitted=False, step=0, evidence=None,
                        reason="Compilazione automatica del modulo non ancora disponibile: completalo tu")
