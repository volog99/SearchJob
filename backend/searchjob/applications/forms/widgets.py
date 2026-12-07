"""Compilazione dei widget del modulo (spec 2026-12-07 §5 «Widget»): select, combobox, date, file, caselle.

Contratto (tappa C0): la logica arriva in I6 (adattata da Skyvern `fuzzy_matcher.match_option`,
`fill_autocomplete`). Fino ad allora nessun widget si compila e ogni campo passa al capo; nessuna opzione si
indovina. Iframe (`frame_locator`) e popup (`context.expect_page`) li gestisce chi chiama, non il widget."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

WidgetKind = Literal["select", "combobox", "date", "file", "checkbox", "text"]


@dataclass(frozen=True)
class WidgetResult:
    ok: bool
    readback: str | None = None  # valore riletto dalla pagina dopo la scrittura
    reason: str | None = None  # perché passa al capo


def match_option(options: Sequence[str], value: str) -> str | None:  # noqa: ARG001 - firma del contratto C0
    """L'opzione che corrisponde a `value`, oppure None: un'opzione incerta non si sceglie mai."""
    return None


def fill_widget(target: Any, kind: WidgetKind, value: str, *, options: Sequence[str] = ()) -> WidgetResult:  # noqa: ARG001 - contratto C0
    return WidgetResult(ok=False, reason="Campo da compilare a mano")
