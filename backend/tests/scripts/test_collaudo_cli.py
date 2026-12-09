"""`scripts/collaudo.py`: server HTTP finto in un thread, chiave mai stampata, schema di `pubblica`. Solo dati finti."""

import importlib.util
import json
import threading
import zipfile
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, get_args

import pytest

from searchjob import collaudo
from searchjob.collaudo import schemas

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("collaudo_cli", ROOT / "scripts" / "collaudo.py")
assert spec and spec.loader
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

KEY = "chiave-finta-1234567890"
SPIA = "SPIA-NOTA-RISERVATA"


def _voce(id_: str, g: str = "G01", tolta: bool = False) -> dict[str, Any]:
    return {"id": id_, "g": g, "pagina": "/prova", "elemento": f"Voce {id_}", "tipo": "pulsante",
            "passi": ["Premi il pulsante", "Secondo passo"], "atteso": "Succede", "esterno": "no", "api": "",
            "noti": SPIA, "tolta": tolta}


def _attempt(voce: str, esito: str, col: str, **kw: Any) -> dict[str, Any]:
    return {"voce": voce, "colonna": col, "prova": 1, "esito": esito, "nota": None, "difetto": None,
            "dopo_pr": None, **kw}


GIRO = {"numero": 2, "cartella": "2-20261205", "versione": "abc", "aperto": "2026-12-05T10:00:00Z",
        "hash_voci": "h", "nota": None}
VOCI = {"giro": GIRO, "voci": [_voce("AVV-01"), _voce("AVV-02"), _voce("AVV-03"), _voce("PROF-01", "G02"),
                               _voce("PROF-02", "G02", tolta=True)], "gruppi": []}
STATI = {"giro": GIRO, "stati": [
    {"voce": "AVV-01", "carlo": _attempt("AVV-01", "ok", "carlo", nota=SPIA),
     "capo": _attempt("AVV-01", "difetto", "capo", nota=SPIA)},
    {"voce": "AVV-02", "carlo": _attempt("AVV-02", "difetto", "carlo", nota=SPIA,
                                         difetto={"gravita": "grave", "pr": 134, "titolo": SPIA},
                                         dopo_pr=140), "capo": None},
    {"voce": "PROF-01", "carlo": _attempt("PROF-01", "attesa", "carlo"), "capo": None},
    # difetto scollegato: `/stato` lo dà con `pr` vuota
    {"voce": "AVV-03", "carlo": None,
     "capo": _attempt("AVV-03", "difetto", "capo", difetto={"gravita": "medio", "pr": None, "titolo": SPIA})},
    # voce da collegare: due difetti, vince la prova più alta; il «ok» più alto non conta
    {"voce": "CV-05", "carlo": _attempt("CV-05", "difetto", "carlo", prova=2),
     "capo": _attempt("CV-05", "difetto", "capo", prova=4)},
    {"voce": "CV-06", "carlo": _attempt("CV-06", "ok", "carlo", prova=5),
     "capo": _attempt("CV-06", "difetto", "capo", prova=3)},
]}
MISSIONI = {"giro": GIRO, "colonna": "carlo", "missioni": [
    {"missione": {"id": "M01", "titolo": SPIA}, "stato": "con_difetti", "gruppo": "tocca_a_te",
     "passi": [{"voce": "AVV-01", "stato": "ok", "pr": None, "titolo": None},
               {"voce": "AVV-02", "stato": "difetto", "pr": 134, "titolo": SPIA},
               {"voce": "AVV-03", "stato": "ok", "pr": None, "titolo": None}],
     "colonne": [{"colonna": "carlo", "verdetto": {"verdetto": "no", "nota": SPIA}}]},
    {"missione": {"id": "M02"}, "stato": "da_fare", "gruppo": "ferme", "passi": [], "colonne": []},
]}


class Fake:
    """Risposte e richieste registrate del server finto."""
    status = 200
    reply: dict[str, Any] = {}
    seen: list[dict[str, Any]] = []
    detail = "Registro del collaudo non disponibile: C:/finto"


@pytest.fixture
def server() -> Iterator[int]:
    Fake.status, Fake.seen, Fake.reply = 200, [], {}
    Fake.detail = "Registro del collaudo non disponibile: C:/finto"

    class H(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            Fake.seen.append({"m": self.command, "p": self.path, "key": self.headers.get(cli.KEY_HEADER),
                              "ctype": self.headers.get("Content-Type"), "body": self.rfile.read(length)})
            path = self.path.removeprefix(cli.API)
            if Fake.status != 200:
                out: Any = {"detail": Fake.detail}
            elif Fake.reply:
                out = Fake.reply
            elif path == "/voci":
                out = VOCI
            elif path == "/stato":
                out = STATI
            elif path == "/missioni":
                out = MISSIONI
            elif path == "/verdetti":
                out = {"missione": "M01", "colonna": "carlo", "verdetto": "si", "nota": None}
            elif path == "/pr":
                out = {"voce": "CV-05", "prova": 4, "pr": 303}
            elif path == "/screenshot":
                out = {"nome": "0123456789abcdef.webp"}
            elif path == "/giri":
                out = GIRO
            else:
                out = {"prova": 3, "inizio": "2026-12-05T10:00:00Z"}
            data = json.dumps(out).encode()
            self.send_response(Fake.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _answer  # noqa: N815

        def log_message(self, *a: object) -> None:
            pass

    httpd = HTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def registro(tmp_path: Path) -> Path:
    reg = tmp_path / "registro"
    reg.mkdir()
    (reg / ".chiave-carlo").write_text(KEY, encoding="utf-8")
    return reg


def run(registro: Path, port: int, *argv: str) -> int:
    return int(cli.main(["--porta", str(port), "--registro", str(registro), *argv]))


def test_names_match_backend() -> None:
    assert cli.KEY_HEADER == collaudo.KEY_HEADER
    assert cli.KEY_FILE == ".chiave-carlo"
    assert set(cli.OUTCOMES) == set(get_args(schemas.Outcome))
    assert set(cli.SEVERITIES) == set(get_args(schemas.Severity))
    assert set(cli.CAUSES) == set(get_args(schemas.Cause))
    assert set(cli.REASONS) == set(get_args(schemas.Reason))
    assert cli.COLUMN in get_args(schemas.Column)
    assert set(cli.VERDICTS) == set(get_args(schemas.Verdict))
    from searchjob.core.config import settings
    assert cli.API == f"{settings.API_V1_STR}/collaudo"
    assert set(cli.LABELS) == set(cli.OUTCOMES)


def test_stato_short_no_notes_no_key(server: int, registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(registro, server, "stato", "--difetti") == 0
    out = capsys.readouterr()
    assert len(out.out.splitlines()) <= 3
    assert "Giro 2" in out.out and "AVV-02 grave PR 134" in out.out
    assert KEY not in out.out + out.err and SPIA not in out.out + out.err
    assert all(r["key"] == KEY for r in Fake.seen)


def test_stato_group_filter(server: int, registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(registro, server, "stato", "--gruppo", "G02")
    assert "1 voci" in capsys.readouterr().out  # PROF-02 è tolta


def test_esito_with_empty_fields_and_shot(server: int, registro: Path, tmp_path: Path) -> None:
    shot = tmp_path / "a.png"
    shot.write_bytes(b"\x89PNG finto")
    assert run(registro, server, "esito", "AVV-01", "ok") == 0
    assert run(registro, server, "esito", "AVV-02", "difetto", "--gravita", "medio", "--titolo", "Titolo",
               "--pr", "134", "--dopo-pr", "135", "--screenshot", str(shot)) == 0
    posts = [s for s in Fake.seen if s["p"].endswith("/esiti")]
    first, second = (json.loads(p["body"]) for p in posts)
    assert first == {"voce": "AVV-01", "colonna": "carlo", "esito": "ok", "motivo": "prova", "screenshot": []}
    assert second["difetto"] == {"gravita": "medio", "titolo": "Titolo", "pr": 134}
    assert second["screenshot"] == ["0123456789abcdef.webp"] and second["dopo_pr"] == 135
    up = next(s for s in Fake.seen if s["p"].endswith("/screenshot"))
    assert up["ctype"].startswith("multipart/form-data") and b'name="voce"' in up["body"]
    assert up["key"] == KEY


def test_inizia_and_giro_nuovo(server: int, registro: Path) -> None:
    assert run(registro, server, "inizia", "AVV-05") == 0
    assert run(registro, server, "giro-nuovo") == 0
    assert json.loads(Fake.seen[0]["body"]) == {"voce": "AVV-05", "colonna": "carlo"}


def _posts(path: str) -> list[dict[str, Any]]:
    return [json.loads(s["body"]) for s in Fake.seen if s["m"] == "POST" and s["p"] == cli.API + path]


def test_verdetto_and_collega_pr(server: int, registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(registro, server, "verdetto", "M01", "si", "--nota", "X") == 0
    assert run(registro, server, "verdetto", "M02", "no") == 0
    assert _posts("/verdetti") == [{"missione": "M01", "colonna": "carlo", "verdetto": "si", "nota": "X"},
                                   {"missione": "M02", "colonna": "carlo", "verdetto": "no"}]
    assert all(s["key"] == KEY for s in Fake.seen)
    assert run(registro, server, "collega-pr", "CV-05", "-") == 0
    assert run(registro, server, "collega-pr", "CV-05", "303") == 0
    assert run(registro, server, "collega-pr", "CV-06", "303") == 0
    assert run(registro, server, "collega-pr", "PROF-01", "7", "--prova", "1") == 0
    assert _posts("/pr") == [{"voce": "CV-05", "prova": 4, "pr": None}, {"voce": "CV-05", "prova": 4, "pr": 303},
                             {"voce": "CV-06", "prova": 3, "pr": 303}, {"voce": "PROF-01", "prova": 1, "pr": 7}]
    capsys.readouterr()
    for voce in ("PROF-01", "NUL-01"):
        assert run(registro, server, "collega-pr", voce, "303") != 0
        assert "Nessun difetto da collegare: usa --prova N" in capsys.readouterr().err
    assert len(_posts("/pr")) == 4


def test_esito_with_mission(server: int, registro: Path) -> None:
    assert run(registro, server, "esito", "AVV-01", "ok", "--missione", "M07") == 0
    assert _posts("/esiti")[0]["missione"] == "M07"


def test_stato_missions_only_ids_counts_and_prs(server: int, registro: Path,
                                                capsys: pytest.CaptureFixture[str]) -> None:
    assert run(registro, server, "stato", "--missioni") == 0
    out = capsys.readouterr()
    assert out.out.splitlines() == ["Giro 2: 2 missioni", "M01 con_difetti: difetto 1, ok 2; PR 134",
                                    "M02 da_fare: nessun passo; PR -"]
    assert SPIA not in out.out + out.err and KEY not in out.out + out.err
    assert [s["p"] for s in Fake.seen] == [f"{cli.API}/missioni"]
    Fake.reply = {"giro": None, "colonna": "carlo", "missioni": []}
    assert run(registro, server, "stato", "--missioni") == 0
    assert "Nessun giro aperto" in capsys.readouterr().out
    assert run(registro, server, "stato", "--missioni", "--difetti") != 0


def test_server_down_message(registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(registro, 1, "stato") != 0
    err = capsys.readouterr().err
    assert "non risponde" in err and KEY not in err and "Error" not in err


def test_server_503_message(server: int, registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Fake.status = 503
    assert run(registro, server, "stato") != 0
    assert "Registro del collaudo non disponibile" in capsys.readouterr().err


def test_server_422_adds_hint(server: int, registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Fake.status, Fake.detail = 422, "La voce non è nel giro corrente"
    assert run(registro, server, "inizia", "AVV-01") != 0
    err = capsys.readouterr().err
    assert "La voce non è nel giro corrente" in err and "controlla id e numeri" in err


def test_unexpected_reply_no_traceback(server: int, registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Fake.reply = {"giro": GIRO, "voci": [{"id": "AVV-01"}], "gruppi": []}
    assert run(registro, server, "stato") != 0
    err = capsys.readouterr().err
    assert "Risposta del server non attesa" in err and "Traceback" not in err and "KeyError" not in err


def test_missing_key_and_registry(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    empty = tmp_path / "vuoto"
    empty.mkdir()
    assert run(empty, 8010, "stato") != 0
    assert "Chiave del collaudo non trovata" in capsys.readouterr().err
    assert run(tmp_path / "manca", 8010, "stato") != 0
    assert "Registro del collaudo non disponibile" in capsys.readouterr().err


def test_pubblica_schema_and_no_spy(server: int, registro: Path, tmp_path: Path) -> None:
    out = tmp_path / "pub"
    assert run(registro, server, "pubblica", str(out)) == 0
    text = (out / "checklist.json").read_text(encoding="utf-8")
    rows = {r["id"]: r for r in json.loads(text)}
    assert SPIA not in text and KEY not in text
    assert set(rows["AVV-01"]) == {"id", "g", "pagina", "elemento", "tipo", "prova", "atteso", "esterno", "api",
                                   "stato", "capo", "pr", "nota"}
    assert rows["AVV-01"]["prova"] == "Premi il pulsante" and rows["AVV-01"]["nota"] == ""
    assert (rows["AVV-01"]["stato"], rows["AVV-01"]["capo"]) == ("✅", "❌")
    assert rows["AVV-02"]["pr"] == [134, 140] and rows["AVV-02"]["capo"] == "da fare"
    assert rows["AVV-03"]["pr"] == [] and rows["AVV-03"]["capo"] == "❌"  # PR scollegata: non compare
    assert rows["AVV-03"]["stato"] == "da fare" and rows["PROF-01"]["stato"] == "⏸"
    assert rows["PROF-02"]["stato"] == "tolta"
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert set(meta) == {"aggiornato", "fase"}


def test_copia_zip_without_key(registro: Path, capsys: pytest.CaptureFixture[str]) -> None:
    giro = registro / "giri" / "2-20261205"
    (giro / "screenshot").mkdir(parents=True)
    (giro / "giro.json").write_text("{}", encoding="utf-8")
    (giro / "esiti.jsonl").write_text("", encoding="utf-8")
    new_files = ("verdetti.jsonl", "pr.jsonl", "passi.jsonl", "aggiunte.jsonl")
    for name in new_files:
        (giro / name).write_text("{}\n", encoding="utf-8")
    (giro / ".chiave-carlo").write_text(KEY, encoding="utf-8")  # per prudenza non entra mai
    (registro / "giri" / "1-20261201").mkdir()
    assert run(registro, 1, "copia") == 0
    zips = list((registro / "copie").glob("*.zip"))
    assert len(zips) == 1 and zips[0].name.startswith("2-20261205-")
    with zipfile.ZipFile(zips[0]) as z:
        names = z.namelist()
        assert any(n.endswith("giro.json") for n in names)
        assert {f"2-20261205/{n}" for n in new_files} <= set(names)
        assert not any(".chiave" in n for n in names)
        assert all(KEY.encode() not in z.read(n) for n in names)
    assert KEY not in capsys.readouterr().out
