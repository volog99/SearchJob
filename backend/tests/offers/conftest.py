"""I test delle offerte non chiamano mai Eurostat (trasporto finto) e non scrivono nella cache vera."""

from pathlib import Path

import httpx
import pytest

from searchjob.core import extcache
from searchjob.core.config import settings
from searchjob.offers import reference_pay


def _offline(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("rete spenta nei test", request=request)


@pytest.fixture(autouse=True)
def no_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extcache, "ROOT", tmp_path / "cache")
    monkeypatch.setattr(reference_pay, "_transport", httpx.MockTransport(_offline))
    monkeypatch.setattr(settings, "SOURCES_ONLINE", True)  # la rete è comunque finta (riga sopra)
