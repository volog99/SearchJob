"""Registro del collaudo: giri, esiti solo in aggiunta, stato, storia, righe rotte e lettura dal vivo (`tail`)."""

import json
import logging
from datetime import timedelta
from pathlib import Path

import pytest

from searchjob import collaudo
from searchjob.collaudo import lock, store
from searchjob.core.config import settings
from searchjob.core.paths import DATA_DIR
from tests.collaudo.fakes import ITEMS, item, write_items

SPY = "SPIA-registro-7Q2"


def _esiti(reg: Path, r: collaudo.Round) -> Path:
    return reg / "giri" / r.cartella / "esiti.jsonl"


def test_default_registry_is_in_data_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "COLLAUDO_DIR", None)
    assert store.registry_path() == DATA_DIR / "collaudo"


def test_registry_unavailable_names_the_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocker = tmp_path / "un-file"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(settings, "COLLAUDO_DIR", str(blocker / "registro"))
    with pytest.raises(collaudo.RegistryUnavailable) as err:
        collaudo.registry()
    assert "non disponibile" in str(err.value) and str(blocker / "registro") in str(err.value)


def test_no_round_yet(reg: Path) -> None:
    assert collaudo.rounds() == [] and collaudo.current_round() is None
    with pytest.raises(collaudo.NoRound):
        collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))


def test_open_round_copies_items_and_version(reg: Path, docs: Path) -> None:
    r = collaudo.open_round("primo giro")
    assert r.numero == 1 and r.versione == "abc1234" and r.nota == "primo giro"
    assert r.cartella.startswith("1-") and len(r.cartella) == len("1-20261205")
    folder = reg / "giri" / r.cartella
    assert (folder / "voci.json").read_bytes() == (docs / "voci.json").read_bytes()
    assert json.loads((folder / "giro.json").read_text(encoding="utf-8"))["hash_voci"] == r.hash_voci
    write_items(docs, [*ITEMS, item("NEW-01")])  # il repo cambia: la copia resta com'era, la vista la vede
    assert (folder / "voci.json").read_bytes() != (docs / "voci.json").read_bytes()
    assert [i.id for i in collaudo.items(r)] == [*(i["id"] for i in ITEMS), "NEW-01"]
    r2 = collaudo.open_round(None)
    assert r2.numero == 2 and r2.hash_voci != r.hash_voci
    assert collaudo.current_round() == r2 and [x.numero for x in collaudo.rounds()] == [1, 2]
    assert "NEW-01" in {i.id for i in collaudo.items(r2)}


def test_version_and_items_read_outside_the_lock(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`git` (fino a 5 s) e la lettura delle voci non tengono il blocco: l'altro server non resta in attesa."""
    monkeypatch.setattr(lock, "WAIT_SECONDS", 0.1)

    def version() -> str:
        with lock.hold(store.registry()):  # dentro il blocco darebbe «registro occupato»
            return "def5678"
    monkeypatch.setattr(store, "_version", version)
    assert collaudo.open_round(None).versione == "def5678"


def test_groups_from_repo(reg: Path) -> None:
    assert [g.id for g in collaudo.groups()] == ["G01", "G03"]


def test_open_round_without_items_file(reg: Path, docs: Path) -> None:
    (docs / "voci.json").unlink()
    with pytest.raises(collaudo.ItemsUnavailable):
        collaudo.open_round(None)
    assert collaudo.rounds() == []


def test_minimal_attempt_is_valid_and_start_estimated(reg: Path) -> None:
    collaudo.open_round(None)
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    assert a.prova == 1 and a.colonna == "capo" and a.nota is None and a.screenshot == []
    assert a.inizio_stimato and a.fine - a.inizio == timedelta(minutes=2)
    assert a.monitor_parziale


def test_begin_sets_real_start(reg: Path) -> None:
    collaudo.open_round(None)
    started = collaudo.begin("capo", "AVV-02")
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="difetto"))
    assert a.inizio == started and not a.inizio_stimato
    b = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok", motivo="riprova"))
    assert b.inizio_stimato  # l'inizio vale per una prova sola


def test_begin_of_other_column_not_used(reg: Path) -> None:
    collaudo.open_round(None)
    collaudo.begin("carlo", "AVV-02")
    assert collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok")).inizio_stimato


def test_state_is_last_row_per_column_and_history(reg: Path) -> None:
    r = collaudo.open_round(None)
    collaudo.record("carlo", collaudo.AttemptIn(voce="AVV-05", esito="difetto",
                                                difetto=collaudo.Defect(gravita="grave", causa="app", pr=134)))
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-05", esito="attesa"))
    collaudo.record("carlo", collaudo.AttemptIn(voce="AVV-05", esito="ok", dopo_pr=134, motivo="riprova"))
    collaudo.record("carlo", collaudo.AttemptIn(voce="AVV-01", esito="saltata"))
    states = {s.voce: s for s in collaudo.state(r)}
    assert set(states) == {"AVV-05", "AVV-01"}
    assert states["AVV-05"].carlo is not None and states["AVV-05"].carlo.esito == "ok"
    assert states["AVV-05"].carlo.prova == 3 and states["AVV-05"].capo is not None
    assert states["AVV-05"].capo.esito == "attesa" and states["AVV-01"].capo is None
    history = collaudo.history(r, "AVV-05")
    assert [h.prova for h in history] == [3, 2, 1]  # la più recente in alto
    assert collaudo.history(r, "AVV-02") == []


def test_unknown_item_and_blocked_by_checked_against_round(reg: Path) -> None:
    collaudo.open_round(None)
    with pytest.raises(collaudo.UnknownItem) as err:
        collaudo.record("capo", collaudo.AttemptIn(voce="ZZZ-99", esito="ok"))
    assert "ZZZ-99" in str(err.value) and "giro 1" in str(err.value)
    with pytest.raises(collaudo.UnknownItem):
        collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="bloccata", bloccata_da="ZZZ-98"))
    with pytest.raises(collaudo.UnknownItem):
        collaudo.begin("capo", "ZZZ-99")


def test_missing_screenshot_rejected(reg: Path) -> None:
    collaudo.open_round(None)
    with pytest.raises(collaudo.UnknownShot):
        collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok", screenshot=["0123456789abcdef.webp"]))


def test_broken_lines_skipped_and_logged_without_content(reg: Path, caplog: pytest.LogCaptureFixture) -> None:
    r = collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    with _esiti(reg, r).open("ab") as f:
        f.write(f'{{"voce": "AVV-02", "nota": "{SPY}" rotta\n'.encode())  # riga intera ma illeggibile
        f.write(f'{{"voce": "AVV-02", "nota": "{SPY}'.encode())  # scrittura a metà, senza a capo
    caplog.set_level(logging.DEBUG)
    assert [s.voce for s in collaudo.state(r)] == ["AVV-01"]
    assert SPY not in caplog.text and "riga 2" in caplog.text
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok"))  # dopo la riga a metà: a capo prima
    assert a.prova == 1 and {s.voce for s in collaudo.state(r)} == {"AVV-01", "AVV-02"}
    assert SPY not in caplog.text


def test_tail_returns_only_complete_lines(reg: Path) -> None:
    r = collaudo.open_round(None)
    end, rows = collaudo.tail(r, 0)
    assert (end, rows) == (0, [])
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok"))
    end, rows = collaudo.tail(r, 0)
    assert [a.voce for _, a in rows] == ["AVV-01", "AVV-02"] and rows[-1][0] == end
    with _esiti(reg, r).open("ab") as f:
        f.write(b'{"voce": "AVV-05"')  # riga ancora in scrittura
    assert collaudo.tail(r, end) == (end, [])
    first_end = rows[0][0]
    again, rest = collaudo.tail(r, first_end)
    assert again == end and [a.voce for _, a in rest] == ["AVV-02"]


@pytest.mark.parametrize("offset", [-1, 5, 10**9])
def test_tail_stale_offset(reg: Path, offset: int) -> None:
    r = collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    with pytest.raises(collaudo.StaleOffset):
        collaudo.tail(r, offset)


def test_round_folder_ignores_junk(reg: Path) -> None:
    collaudo.open_round(None)
    (reg / "giri" / "appunti").mkdir()
    (reg / "giri" / "7-20261205").mkdir()  # cartella senza giro.json: non è un giro
    assert [r.numero for r in collaudo.rounds()] == [1]
    assert collaudo.open_round(None).numero == 8  # il numero non si riusa mai
