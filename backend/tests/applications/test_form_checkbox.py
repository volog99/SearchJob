"""B20: caselle di spunta: sì/si/yes/true/1 = spuntata, no/false/0 = non spuntata, altro = lasciata all'utente."""

from typing import Any

import pytest

from searchjob.applications.forms.agent import _fill
from searchjob.applications.forms.fields import FillPlan, FormField, checkbox_state
from searchjob.applications.forms.snapshot import Snapshot


@pytest.mark.parametrize(("value", "state"), [("Sì", True), ("si", True), ("YES", True), ("true", True), ("1", True),
                                              ("No", False), ("false", False), ("0", False), ("forse", None), ("", None)])
def test_checkbox_state(value: str, state: bool | None) -> None:
    assert checkbox_state(value) is state


class _El:
    def __init__(self, log: list[str], ref: str) -> None:
        self.log, self.ref = log, ref

    def check(self, timeout: Any = None) -> None:
        self.log.append(f"check {self.ref}")

    def uncheck(self, timeout: Any = None) -> None:
        self.log.append(f"uncheck {self.ref}")


class _Page:
    def __init__(self) -> None:
        self.log: list[str] = []

    def get_by_ref(self, ref: str) -> _El:
        return _El(self.log, ref)


def test_fill_reads_italian_yes() -> None:
    fields = [FormField(ref=r, role="checkbox", label=r, kind="checkbox") for r in ("a", "b", "c")]
    page, filled = _Page(), {}
    _fill(page, Snapshot(fields=fields), FillPlan(values={"a": "Sì", "b": "no", "c": "forse"}), {}, filled)
    assert page.log == ["check a", "uncheck b"] and set(filled) == {"a", "b"}
