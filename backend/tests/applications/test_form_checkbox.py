"""B20: caselle di spunta: sì/si/yes/true/1 = spuntata, no/false/0 = non spuntata, altro = lasciata all'utente."""

from typing import Any

import pytest

from searchjob.applications.forms import agent
from searchjob.applications.forms.agent import _fill
from searchjob.applications.forms.fields import FillPlan, FormField, checkbox_state
from searchjob.applications.forms.snapshot import Snapshot
from searchjob.applications.forms.widgets import WidgetResult


@pytest.mark.parametrize(("value", "state"), [("Sì", True), ("si", True), ("YES", True), ("true", True), ("1", True),
                                              ("No", False), ("false", False), ("0", False), ("forse", None), ("", None)])
def test_checkbox_state(value: str, state: bool | None) -> None:
    assert checkbox_state(value) is state


class _Page:
    def get_by_ref(self, ref: str) -> str:
        return ref


def test_fill_reads_italian_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    """La casella passa al widget (`fill_widget`, che la spunta e la rilegge); una risposta non chiara non lo tocca."""
    log: list[tuple[str, str, str]] = []

    def widget(target: str, kind: str, value: str, **_k: Any) -> WidgetResult:
        log.append((target, kind, value))
        return WidgetResult(ok=True, readback=value)

    monkeypatch.setattr(agent, "fill_widget", widget)
    fields = [FormField(ref=r, role="checkbox", label=r, kind="checkbox") for r in ("a", "b", "c")]
    filled: dict[str, str] = {}
    _fill(_Page(), Snapshot(fields=fields), FillPlan(values={"a": "Sì", "b": "no", "c": "forse"}), {}, filled)
    assert log == [("a", "checkbox", "Sì"), ("b", "checkbox", "no")] and set(filled) == {"a", "b"}
