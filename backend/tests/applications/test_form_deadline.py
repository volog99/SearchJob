"""Il limite di tempo del modulo vale anche dentro un passaggio con molti campi (senza browser)."""

import time
from typing import Any

from searchjob.applications.forms.agent import _fill
from searchjob.applications.forms.fields import FillPlan, FormField
from searchjob.applications.forms.snapshot import Snapshot


class _SlowField:
    def __init__(self, page: "_Page") -> None:
        self.page = page

    def fill(self, value: str, **kw: Any) -> None:
        self.page.timeouts.append(kw.get("timeout"))
        time.sleep(0.05)


class _Page:
    def __init__(self) -> None:
        self.timeouts: list[Any] = []

    def get_by_ref(self, ref: str) -> _SlowField:
        return _SlowField(self)


def test_deadline_checked_between_fields() -> None:
    fields = [FormField(ref=f"e{i}", role="textbox", label=f"Campo {i}", kind="text") for i in range(10)]
    plan = FillPlan(values={f.ref: "x" for f in fields})
    page, filled = _Page(), {}
    ok = _fill(page, Snapshot(fields=fields), plan, {}, filled, until=time.monotonic() + 0.12)
    assert ok is False and 0 < len(filled) < 10
    assert all(t is not None and t <= 120 for t in page.timeouts)  # ogni azione aspetta al massimo il tempo rimasto
