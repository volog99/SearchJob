"""Problemi minori rinviati della Fase 5: GU, L. 68/99, lingue, livelli CCNL, export, client e download."""

import httpx
import pytest

from searchjob.jobs import ccnl
from searchjob.jobs.protected import protected_marker
from searchjob.jobs.requirements_check import check_requirement
from searchjob.jobs.sources.gu_concorsi import _job
from searchjob.jobs.webpolicy import safe_get
from searchjob.profiles.sheet import Sheet


def _item(title: str) -> str:
    return (f"<item><title>{title}</title><link>https://www.gazzettaufficiale.it/atto/1</link>"
            "<pubDate>Mon, 09 Nov 2026 10:00:00 GMT</pubDate></item>")


@pytest.mark.parametrize("title", ["UNIVERSITA' COMMERCIALE LUIGI BOCCONI - CONCORSO",
                                   "COMUNE DI PROVA - MOBILITA' (scad. 30 novembre 2026)"])
def test_gu_titles_without_deadline_or_with_apostrophe(title: str) -> None:
    assert _job(_item(title)) is not None


def test_both_articles_are_generic() -> None:
    assert protected_marker("Posto riservato agli iscritti art. 1 e 18 della L. 68/99") == "generic"


def test_language_synonyms_and_prefix() -> None:
    sheet = Sheet.model_validate({"languages": [{"language": "English", "fluency": "C1"}]})
    assert check_requirement({"tipo": "lingua", "valore": "lingua inglese B2"}, sheet) == "ok"
    assert check_requirement({"tipo": "lingua", "valore": "inglese B2"}, sheet) == "ok"


def test_language_level_is_not_ccnl_level() -> None:
    assert ccnl._level("ccnl metalmeccanico, richiesto inglese livello c1") is None
    assert ccnl._level("ccnl metalmeccanico livello c3") == "C3"


def test_xlsx_cells_have_no_visible_apostrophe() -> None:
    import io
    import zipfile

    from searchjob.jobs.export import export_jobs
    from searchjob.jobs.models import Job

    job = Job(data={"title": "=SOMMA(1;2)", "company": "+39 035 1234"})
    data = export_jobs([(job, None, [])], "xlsx")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        strings = z.read("xl/sharedStrings.xml").decode().replace("&apos;", "'")
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "<f>" not in sheet and "'=SOMMA" not in strings and "=SOMMA(1;2)" in strings
    assert "'+39" not in strings


def test_fetch_helpers_do_not_leave_clients_open(monkeypatch: pytest.MonkeyPatch, db) -> None:  # noqa: ANN001
    from searchjob.jobs import find_sources, recipe_learn

    made: list[object] = []
    real = httpx.Client

    class Tracking(real):  # type: ignore[misc,valid-type]
        def __init__(self, *a: object, **k: object) -> None:
            made.append(self)
            super().__init__(*a, **k)

    monkeypatch.setattr(httpx, "Client", Tracking)
    find_sources._fetch(db)
    recipe_learn._default_http(db)
    assert made == []  # nessun client creato in anticipo e lasciato aperto


def test_download_size_cap() -> None:
    big = b"x" * (11 * 1024 * 1024)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=big)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, pytest.raises(ValueError):
        safe_get(client, "https://api.finto.it/enorme.json")
