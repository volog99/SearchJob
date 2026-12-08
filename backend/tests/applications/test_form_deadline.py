"""Il limite di tempo del modulo vale anche dentro un passaggio con molti campi (senza browser).

Orologio finto: ogni campo «dura» 50 ms senza aspettare davvero, così l'esito non dipende dal carico della
macchina (prima `time.sleep` e un limite di 120 ms reali).
"""

from types import SimpleNamespace
from typing import Any

import pytest

from searchjob.applications.forms import agent
from searchjob.applications.forms.agent import _fill
from searchjob.applications.forms.fields import FillPlan, FormField
from searchjob.applications.forms.snapshot import Snapshot
from searchjob.applications.forms.widgets import WidgetResult


class _Page:
    def __init__(self) -> None:
        self.written: list[str] = []
        self.clock = [0.0]

    def get_by_ref(self, ref: str) -> str:
        return ref


def test_deadline_checked_between_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    """Il tempo si controlla prima di ogni campo: dopo il limite nessun widget parte (ognuno aspetta al massimo pochi
    secondi per azione, `widgets._TIMEOUT_MS`)."""
    fields = [FormField(ref=f"e{i}", role="textbox", label=f"Campo {i}", kind="text") for i in range(10)]
    plan = FillPlan(values={f.ref: "x" for f in fields})
    page, filled = _Page(), {}

    def slow(target: str, kind: str, value: str, **_k: Any) -> WidgetResult:
        page.written.append(target)
        page.clock[0] += 0.05
        return WidgetResult(ok=True, readback=value)

    monkeypatch.setattr(agent, "time", SimpleNamespace(monotonic=lambda: page.clock[0]))
    monkeypatch.setattr(agent, "widget_kind", lambda target, kind: "text")
    monkeypatch.setattr(agent, "fill_widget", slow)
    reason = _fill(page, Snapshot(fields=fields), plan, {}, filled, until=page.clock[0] + 0.12)
    assert reason == agent.SLOW and len(filled) == 3  # 0, 50 e 100 ms: al quarto campo il tempo è finito
    assert page.written == ["e0", "e1", "e2"]  # nessuna scrittura dopo il limite
