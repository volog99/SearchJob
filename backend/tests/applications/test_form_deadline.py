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


class _SlowField:
    def __init__(self, page: _Page) -> None:
        self.page = page

    def fill(self, value: str, **kw: Any) -> None:
        self.page.timeouts.append(kw.get("timeout"))
        self.page.clock[0] += 0.05


class _Page:
    def __init__(self) -> None:
        self.timeouts: list[Any] = []
        self.clock = [0.0]

    def get_by_ref(self, ref: str) -> _SlowField:
        return _SlowField(self)


def test_deadline_checked_between_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    fields = [FormField(ref=f"e{i}", role="textbox", label=f"Campo {i}", kind="text") for i in range(10)]
    plan = FillPlan(values={f.ref: "x" for f in fields})
    page, filled = _Page(), {}
    monkeypatch.setattr(agent, "time", SimpleNamespace(monotonic=lambda: page.clock[0]))
    ok = _fill(page, Snapshot(fields=fields), plan, {}, filled, until=page.clock[0] + 0.12)
    assert ok is False and len(filled) == 3  # 0, 50 e 100 ms: al quarto campo il tempo è finito
    assert all(t is not None and t <= 120 for t in page.timeouts)  # ogni azione aspetta al massimo il tempo rimasto
