"""`scripts/stapply_aziende.py`: catalogo delle aziende italiane per ATS (piano fonti-mappa F2). Dati finti, niente rete."""

import csv
import importlib.util
import io
from pathlib import Path

import httpx
import pytest
import yaml

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "stapply_aziende.py"
spec = importlib.util.spec_from_file_location("stapply_aziende", SCRIPT)
assert spec and spec.loader
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)

BASE = "https://storage.stapply.ai/jobs/v1"


def _csv(*rows: list[str]) -> bytes:
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode()


JOBS = ["url", "company", "country_iso", "description"]
COMPANIES = ["name", "slug", "url"]
FILES = {
    "join_com/companies.csv": _csv(
        COMPANIES, ["Acme Italia", "acme", "https://join.com/companies/acme"],
        ["Beta", "beta", "https://join.com/companies/beta"],
        ["Cattiva", "cattiva", "https://evil.example/cattiva"]),
    "join_com/jobs.csv": _csv(
        JOBS, ["https://join.com/companies/acme/jobs/1", "Acme Italia", "IT", "riga uno\nriga due, " + "x" * 300_000],
        ["https://join.com/companies/acme/jobs/2", "Acme Italia", "IT", ""],
        ["https://join.com/companies/beta/jobs/3", "Beta", "DE", ""],
        ["https://evil.example/cattiva/4", "Cattiva", "IT", ""]),
    "teamtailor/companies.csv": _csv(COMPANIES, ["Gamma Spa", "gamma", "https://gamma.teamtailor.com"]),
    "teamtailor/jobs.csv": _csv(JOBS, ["https://lavora.gamma.example/jobs/9", "Gamma Spa", "IT", ""]),
}


def _manifest() -> dict:
    names = ["join_com", "teamtailor", "icims"]  # icims: nessun adattatore, non si legge
    return {"by_ats": {n: {"csv": f"{BASE}/{n}/jobs.csv", "size_bytes": 2_000_000_000} for n in names},
            "by_ats_companies": {n: {"csv": f"{BASE}/{n}/companies.csv", "size_bytes": 1000} for n in names}}


def _client(broken: str | None = None, manifest: dict | None = None, seen: list[str] | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url).removeprefix(BASE + "/")
        if seen is not None:
            seen.append(path)
        if path == "manifest.json":
            return httpx.Response(200, json=manifest or _manifest())
        if path == broken:
            def cut():
                yield FILES[path][:40]
                raise httpx.ReadError("connessione chiusa")

            return httpx.Response(200, content=cut())
        return httpx.Response(200, content=FILES[path])

    return httpx.Client(transport=httpx.MockTransport(handler))


def _run(out: Path, args: list[str] | None = None, answer: str = "s", **kw) -> int:
    with _client(**kw) as client:
        return script.main(args or [], client=client, out=out, ask=lambda _: answer)


def test_only_italian_jobs_of_supported_ats(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out, seen = tmp_path / "aziende_ats.yaml", []
    assert _run(out, seen=seen) == 0
    text = out.read_text(encoding="utf-8")
    assert "CC0" in text and BASE in text and "# Data:" in text
    assert yaml.safe_load(text)["aziende"] == [
        {"nome": "Acme Italia", "ats": "join", "slug": "acme", "url": "https://join.com/companies/acme", "annunci": 2},
        {"nome": "Gamma Spa", "ats": "teamtailor", "slug": "gamma", "url": "https://gamma.teamtailor.com",
         "annunci": 1},
    ]
    assert not any(p.startswith("icims") for p in seen)
    assert "4,0 GB" in capsys.readouterr().out  # totale mostrato prima di scaricare


def test_without_confirmation_nothing_is_downloaded(tmp_path: Path) -> None:
    out, seen = tmp_path / "a.yaml", []
    assert _run(out, answer="", seen=seen) == 1
    assert seen == ["manifest.json"] and not out.exists()


def test_yes_option_downloads_without_asking(tmp_path: Path) -> None:
    out, asked = tmp_path / "a.yaml", []
    with _client() as client:
        assert script.main(["--si"], client=client, out=out, ask=lambda q: asked.append(q) or "n") == 0
    assert not asked and out.exists()


def test_a_manatal_company_missing_from_the_list_is_taken_from_its_jobs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    page = "https://www.careers-page.com"
    monkeypatch.setitem(FILES, "manatal/companies.csv", _csv(COMPANIES, ["Delta", "delta", f"{page}/delta"]))
    monkeypatch.setitem(FILES, "manatal/jobs.csv", _csv(
        JOBS, [f"{page}/nuova-srl/job/A1", "", "IT", ""],  # senza nome: non si inventa
        [f"{page}/nuova-srl/job/A2", "Nuova Srl", "IT", ""],
        [f"{page}/Nuova-Srl/job/A3", "Nuova Srl", "IT", ""],
        [f"{page}/estera/job/B1", "Estera", "DE", ""],
        ["https://evil.example/furba/job/C1", "Furba", "IT", ""],
        ["http://www.careers-page.com:bad/x", "Rotta", "IT", ""]))
    manifest = _manifest()
    for key, kind in (("by_ats", "jobs"), ("by_ats_companies", "companies")):
        manifest[key]["manatal"] = {"csv": f"{BASE}/manatal/{kind}.csv", "size_bytes": 1000}
    out = tmp_path / "a.yaml"
    assert _run(out, ["--ats", "manatal"], manifest=manifest) == 0
    assert yaml.safe_load(out.read_text(encoding="utf-8"))["aziende"] == [
        {"nome": "Nuova Srl", "ats": "manatal", "slug": "nuova-srl", "url": f"{page}/nuova-srl", "annunci": 2}]
    # stesso nome di un'azienda in elenco, ma l'indirizzo dice un'altra bacheca: vale l'indirizzo
    monkeypatch.setitem(FILES, "manatal/jobs.csv", _csv(JOBS, [f"{page}/delta-italia/job/D1", "Delta", "IT", ""]))
    assert _run(out, ["--ats", "manatal"], manifest=manifest) == 0
    assert [a["slug"] for a in yaml.safe_load(out.read_text(encoding="utf-8"))["aziende"]] == ["delta-italia"]


def test_a_broken_download_keeps_the_old_catalog(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "a.yaml"
    out.write_text("aziende: []\n# vecchio\n", encoding="utf-8")
    assert _run(out, broken="teamtailor/jobs.csv") == 1
    assert out.read_text(encoding="utf-8") == "aziende: []\n# vecchio\n"
    assert list(tmp_path.iterdir()) == [out]
    assert "ReadError" not in capsys.readouterr().out


def test_one_ats_keeps_the_entries_of_the_others(tmp_path: Path) -> None:
    out = tmp_path / "a.yaml"
    assert _run(out) == 0
    seen: list[str] = []
    assert _run(out, ["--ats", "join"], seen=seen) == 0
    assert [a["ats"] for a in yaml.safe_load(out.read_text(encoding="utf-8"))["aziende"]] == ["join", "teamtailor"]
    assert not any(p.startswith("teamtailor") for p in seen)


def test_unknown_ats_and_foreign_addresses_are_refused(tmp_path: Path) -> None:
    out, seen = tmp_path / "a.yaml", []
    assert _run(out, ["--ats", "icims"], seen=seen) == 1
    bad = _manifest()
    bad["by_ats"]["join_com"]["csv"] = "https://storage.stapply.ai.evil.example/jobs.csv"
    assert _run(out, manifest=bad, seen=seen) == 1
    assert set(seen) == {"manifest.json"} and not out.exists()


def test_the_same_company_listed_twice_is_counted_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(FILES, "join_com/companies.csv", _csv(
        COMPANIES, ["Acme Italia", "acme", "https://join.com/companies/acme"],
        ["Acme Srl", "Acme", "https://join.com/companies/Acme"]))
    # il primo annuncio si abbina solo per nome (dominio proprio), col nome della riga sostituita
    monkeypatch.setitem(FILES, "join_com/jobs.csv", _csv(
        JOBS, ["https://lavora.acme.example/1", "Acme Italia", "IT", ""],
        ["https://join.com/companies/acme/jobs/2", "Acme Srl", "IT", ""]))
    out = tmp_path / "a.yaml"
    assert _run(out, ["--ats", "join"]) == 0
    [entry] = yaml.safe_load(out.read_text(encoding="utf-8"))["aziende"]
    assert (entry["nome"], entry["annunci"]) == ("Acme Srl", 1)


@pytest.mark.parametrize("old", ["", "aziende: testo\n", "- elenco\n",
                                 "aziende:\n- riga rotta\n- {ats: teamtailor}\n- null\n"])
def test_broken_old_entries_are_dropped(tmp_path: Path, old: str) -> None:
    out = tmp_path / "a.yaml"
    out.write_text(old, encoding="utf-8")
    assert _run(out, ["--ats", "join"]) == 0
    assert [a["nome"] for a in yaml.safe_load(out.read_text(encoding="utf-8"))["aziende"]] == ["Acme Italia"]


def test_an_unreadable_old_catalog_stops_before_any_download(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out, seen, asked = tmp_path / "a.yaml", [], []
    out.write_text("aziende: [\n", encoding="utf-8")
    with _client(seen=seen) as client:
        assert script.main(["--ats", "join"], client=client, out=out, ask=lambda q: asked.append(q) or "s") == 1
    assert seen == ["manifest.json"] and not asked and out.read_text(encoding="utf-8") == "aziende: [\n"
    assert "illeggibile" in capsys.readouterr().out
    assert _run(out) == 0  # il giro completo lo riscrive


def test_a_size_that_is_not_a_number_gives_our_message(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = _manifest()
    bad["by_ats"]["join_com"]["size_bytes"] = "tanti"
    assert _run(tmp_path / "a.yaml", manifest=bad) == 1
    said = capsys.readouterr().out
    assert "dimensione" in said and "invalid literal" not in said


def test_a_page_that_is_not_the_expected_csv_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(FILES, "join_com/jobs.csv", b"<html>errore</html>\n")
    out = tmp_path / "a.yaml"
    assert _run(out) == 1 and not out.exists()
