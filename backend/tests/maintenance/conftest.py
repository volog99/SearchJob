"""I task del database condiviso dei test (ricerche lasciate «in corso» da altri file) non fermano la manutenzione:
qui una ricerca è in corso solo quando un test lo dice."""

import pytest

from searchjob.maintenance import service


@pytest.fixture(autouse=True)
def no_search_running(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "search_running", lambda: False)
