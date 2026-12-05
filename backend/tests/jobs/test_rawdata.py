"""Dati grezzi delle pagine rese (spec js-formati §6): JSON nostro in `data/grezzi/<fonte>/`, solo l'ultimo giro,
dati di terzi tolti, tetti di dimensione, scadenza dopo 7 giorni, nessun percorso fuori dalla cartella. Dati finti."""

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

import pytest

from searchjob.jobs import rawdata, render
from searchjob.jobs.endpoint_probe import Captured

PAGE = "https://ditta-finta.it/lavora"
HTML = ("<html><body><h1>Magazziniere</h1><p>Referente: Mario Rossi, mario.rossi@ditta-finta.it, "
        "tel. +39 333 123 4567</p></body></html>")
JOBS = {"offerte": [{"title": "Magazziniere", "contatto": "Referente: Giulia Bianchi",
                     "email": "hr@ditta-finta.it", "telefono": "333 765 4321", "cellulare": 3337654321,
                     "posti": 3}]}


def _cap(body: Any, headers: dict[str, str] | None = None, url: str = "https://ditta-finta.it/api/offerte") -> Captured:
    text = body if isinstance(body, str) else json.dumps(body)
    return Captured(url, "GET", 200, "application/json", headers or {"accept": "application/json"}, text)


def _rendered(**over: Any) -> render.Rendered:
    data: dict[str, Any] = {"html": HTML, "status": 200, "json_responses": [_cap(JOBS)],
                            "state": {"__NEXT_DATA__": json.dumps({"props": {"referente": "Referente: Luca Verdi"}})}}
    return render.Rendered(**{**data, **over})


@pytest.fixture()
def raw_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(rawdata, "RAW_DIR", tmp_path / "grezzi")
    return tmp_path / "grezzi"


def _saved(source_id: uuid.UUID) -> dict[str, Any]:
    data = rawdata.read(source_id)
    assert data is not None
    return json.loads(data)


def test_third_party_data_never_saved(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    secret = _cap({"offerte": []}, headers={"cookie": "sessione=segreta"}, url="https://ditta-finta.it/api/mie")
    rawdata.RawRun(sid).add(PAGE, _rendered(json_responses=[_cap(JOBS), secret])).flush()
    text = (raw_dir / sid.hex / rawdata.FILE_NAME).read_text(encoding="utf-8")
    for leak in ("Mario Rossi", "mario.rossi@", "123 4567", "Giulia Bianchi", "hr@ditta-finta.it", "765 4321",
                 "3337654321", "Luca Verdi", "segreta", "cookie", "/api/mie"):
        assert leak not in text, leak
    data = json.loads(text)
    page = data["pages"][0]
    assert data["format"] == rawdata.FORMAT and data["source_id"] == str(sid)
    assert page["url"] == PAGE and page["status"] == 200 and "Magazziniere" in page["html"]
    assert page["responses"][0]["body"]["offerte"][0]["title"] == "Magazziniere"
    assert page["responses"][0]["body"]["offerte"][0]["posti"] == 3  # i numeri brevi restano numeri
    assert "request_headers" not in json.dumps(page)


def test_only_the_last_run_is_kept(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    first = rawdata.RawRun(sid)
    first.add(PAGE, _rendered(html="<p>Prima pagina</p>"))
    first.add(PAGE + "?p=2", _rendered(html="<p>Seconda pagina</p>"))
    first.flush()
    assert len(_saved(sid)["pages"]) == 2
    rawdata.RawRun(sid).add(PAGE, _rendered(html="<p>Giro nuovo</p>")).flush()
    pages = _saved(sid)["pages"]
    assert [p["html"] for p in pages] == ["<p>Giro nuovo</p>"]


def test_failed_page_is_kept_with_its_reason(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    rawdata.RawRun(sid).add(PAGE, render.Rendered(reason=render.TOO_SLOW)).flush()
    assert _saved(sid)["pages"][0]["reason"] == render.TOO_SLOW


def test_size_caps(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = uuid.uuid4()
    monkeypatch.setattr(rawdata, "HTML_MAX", 50)
    monkeypatch.setattr(rawdata, "BODY_MAX", 20)
    rawdata.RawRun(sid).add(PAGE, _rendered(html="x" * 80)).flush()
    page = _saved(sid)["pages"][0]
    assert page["html"] == "x" * 50 and page["html_truncated"] is True
    assert isinstance(page["responses"][0]["body"], str) and page["responses"][0]["truncated"] is True
    monkeypatch.setattr(rawdata, "PAGES_MAX", 1)
    rawdata.RawRun(sid).add(PAGE, _rendered()).add(PAGE + "?p=2", _rendered()).flush()
    data = _saved(sid)
    assert len(data["pages"]) == 1 and data["skipped_pages"] == 1
    monkeypatch.setattr(rawdata, "PAGES_MAX", 20)
    monkeypatch.setattr(rawdata, "FILE_MAX", 1)  # nemmeno una pagina ci sta
    rawdata.RawRun(sid).add(PAGE, _rendered()).add(PAGE + "?p=2", _rendered()).flush()
    data = _saved(sid)
    assert data["pages"] == [] and data["skipped_pages"] == 2


def test_written_once_per_run(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = uuid.uuid4()
    writes: list[int] = []
    real = rawdata._write
    monkeypatch.setattr(rawdata, "_write", lambda source_id, data: writes.append(1) or real(source_id, data))
    run = rawdata.RawRun(sid).add(PAGE, _rendered()).add(PAGE + "?p=2", _rendered())
    assert writes == [] and rawdata.info(sid) is None  # niente disco durante il giro (sessione aperta)
    run.flush()
    assert writes == [1] and len(_saved(sid)["pages"]) == 2
    rawdata.RawRun(sid).flush()  # giro senza pagine rese: resta quello di prima
    assert writes == [1] and len(_saved(sid)["pages"]) == 2


def test_temporary_file_has_a_unique_name(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = uuid.uuid4()
    names: list[str] = []
    real = rawdata.os.replace
    monkeypatch.setattr(rawdata.os, "replace", lambda src, dst: names.append(Path(src).name) or real(src, dst))
    rawdata.RawRun(sid).add(PAGE, _rendered()).flush()
    rawdata.RawRun(sid).add(PAGE, _rendered()).flush()
    assert len(set(names)) == 2 and all(n.endswith(".tmp") for n in names)
    assert [p.name for p in (raw_dir / sid.hex).iterdir()] == [rawdata.FILE_NAME]


@pytest.mark.parametrize("content", [b"{non json", b"[1, 2]", b'{"format": "altro"}', b"\xff\xfe"])
def test_corrupted_file_is_not_read(raw_dir: Path, content: bytes) -> None:
    sid = uuid.uuid4()
    (raw_dir / sid.hex).mkdir(parents=True)
    (raw_dir / sid.hex / rawdata.FILE_NAME).write_bytes(content)
    assert rawdata.read(sid) is None


def test_deep_json_does_not_stop_the_source(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    deep = "[" * 100_000 + "]" * 100_000
    rawdata.RawRun(sid).add(PAGE, _rendered(json_responses=[_cap(deep)], state={"__NUXT__": deep})).flush()
    assert _saved(sid)["pages"][0]["html"]


def test_expired_after_seven_days(raw_dir: Path) -> None:
    old, new = uuid.uuid4(), uuid.uuid4()
    rawdata.RawRun(old).add(PAGE, _rendered()).flush()
    week = time.time() - rawdata.KEEP_SECONDS - 60
    os.utime(raw_dir / old.hex / rawdata.FILE_NAME, (week, week))
    assert rawdata.info(old) is None and rawdata.read(old) is None
    assert not (raw_dir / old.hex).exists()
    rawdata.RawRun(old).add(PAGE, _rendered()).flush()
    os.utime(raw_dir / old.hex / rawdata.FILE_NAME, (week, week))
    rawdata.RawRun(new).add(PAGE, _rendered()).flush()  # ogni salvataggio toglie anche i giri scaduti delle altre fonti
    assert not (raw_dir / old.hex).exists() and rawdata.info(new) is not None


def test_info_and_delete(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    assert rawdata.info(sid) is None and rawdata.delete(sid) is False
    rawdata.RawRun(sid).add(PAGE, _rendered()).flush()
    found = rawdata.info(sid)
    assert found is not None and found["size"] > 0 and found["saved_at"].tzinfo is not None
    assert rawdata.delete(sid) is True and rawdata.info(sid) is None


@pytest.mark.parametrize("bad", ["../altro", "..", "Ditta Finta", "a/b", "C:\\Windows", ""])
def test_no_path_outside_the_folder(raw_dir: Path, bad: str) -> None:
    with pytest.raises(ValueError):
        rawdata.folder(bad)
    assert rawdata.info(bad) is None and rawdata.read(bad) is None and rawdata.delete(bad) is False


def test_folder_is_the_source_id_only(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    assert rawdata.folder(sid) == raw_dir / sid.hex
    assert rawdata.folder("{" + str(sid) + "}") == raw_dir / sid.hex


def test_purge_leaves_other_files_alone(raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True)
    (raw_dir / "leggimi.txt").write_text("non toccare", encoding="utf-8")
    (raw_dir / "cartella-mia").mkdir()
    rawdata.purge()
    assert (raw_dir / "leggimi.txt").exists() and (raw_dir / "cartella-mia").exists()


def test_disk_error_does_not_stop_the_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocked = tmp_path / "file"
    blocked.write_text("non è una cartella", encoding="utf-8")
    monkeypatch.setattr(rawdata, "RAW_DIR", blocked)
    rawdata.RawRun(uuid.uuid4()).add(PAGE, _rendered()).flush()  # nessuna eccezione


def test_without_source_nothing_is_written(raw_dir: Path) -> None:
    rawdata.RawRun(None).add(PAGE, _rendered()).flush()
    assert not raw_dir.exists()


def test_har_export(raw_dir: Path) -> None:
    sid = uuid.uuid4()
    rawdata.RawRun(sid).add(PAGE, _rendered()).flush()
    data = rawdata.read(sid)
    assert data is not None
    har = json.loads(rawdata.to_har(data))["log"]
    assert har["version"] == "1.2" and len(har["pages"]) == 1
    page, response = har["entries"]
    assert page["request"]["url"] == PAGE and page["response"]["content"]["mimeType"] == "text/html"
    assert response["response"]["content"]["mimeType"] == "application/json"
    assert json.loads(response["response"]["content"]["text"])["offerte"][0]["title"] == "Magazziniere"
    assert all(e["request"]["headers"] == [] and e["request"]["cookies"] == [] and e["response"]["headers"] == []
               for e in har["entries"])
    assert "Mario Rossi" not in json.dumps(har)


def test_read_page_keeps_the_raw_data(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = uuid.uuid4()
    monkeypatch.setattr(render, "render_page", lambda url, lim=None, **kw: _rendered())
    run = rawdata.RawRun(sid)
    html, _ = render.read_page(PAGE, None, "jsonld", raw=run)
    run.flush()
    assert html == HTML and _saved(sid)["pages"][0]["url"] == PAGE
    monkeypatch.setattr(render, "render_page", lambda url, lim=None, **kw: render.Rendered(reason=render.TOO_SLOW))
    run = rawdata.RawRun(sid)
    with pytest.raises(render.RenderFailed):
        render.read_page(PAGE, None, "jsonld", raw=run)
    run.flush()
    assert _saved(sid)["pages"][0]["reason"] == render.TOO_SLOW
