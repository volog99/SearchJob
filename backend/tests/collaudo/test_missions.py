"""Vista unita di voci e missioni e `aggiunte.jsonl` (spec «Voci e missioni nel giro aperto»): il repo vince per i
suoi id, voce nuova o tolta, passo aggiunto che resta nel giro passato, riavvio senza righe nuove, file non valido,
`missioni.json` mancante, nessun `RegistryBusy` dopo un cambio del repo, letture senza blocco. Più la validazione del
`docs/collaudo/missioni.json` vero."""

import contextlib
import json
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from searchjob import collaudo
from searchjob.collaudo import lock, store, view
from tests.collaudo.fakes import (
    ITEMS,
    MISSIONS,
    item,
    mission,
    step,
    write_items,
    write_missions,
)

REAL_MISSIONS = Path(__file__).resolve().parents[3] / "docs" / "collaudo" / "missioni.json"


def _additions(reg: Path, r: collaudo.Round) -> list[dict[str, object]]:
    path = reg / "giri" / r.cartella / "aggiunte.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _ids(missions: list[collaudo.Mission]) -> list[str]:
    return [m.id for m in missions]


def test_real_missions_file_is_valid() -> None:
    """Il file generato da T1 (`scripts/collaudo_missioni.py`) passa lo schema chiuso del backend."""
    missions = TypeAdapter(list[collaudo.Mission]).validate_json(REAL_MISSIONS.read_bytes())
    assert missions and len({m.id for m in missions}) == len(missions)


def test_repo_wins_for_its_ids_and_keeps_its_order(reg: Path, docs: Path) -> None:
    r = collaudo.open_round(None)
    changed = mission("M01", [step("AVV-01"), step("AVV-02"), step("AVV-05")])
    write_missions(docs, [MISSIONS[2], changed])  # M02 tolta dal repo: resta dalla copia, in fondo
    assert _ids(collaudo.missions(r)) == ["M03", "M01", "M02"]
    assert [s.voce for s in collaudo.missions(r)[1].passi] == ["AVV-01", "AVV-02", "AVV-05"]


def test_new_and_removed_items(reg: Path, docs: Path) -> None:
    r = collaudo.open_round(None)
    write_items(docs, [ITEMS[1], ITEMS[3], item("NEW-01"), item("AVV-05", tolta=True)])
    ids = {i.id: i for i in collaudo.items(r)}
    assert "NEW-01" in ids and "AVV-01" in ids  # la voce sparita dal repo resta dalla copia
    assert [i.id for i in collaudo.items(r)].count("AVV-05") == 1 and ids["AVV-05"].tolta
    collaudo.sync_additions(r)
    added = {(row["tipo"], row["dati"]["id"]) for row in _additions(reg, r)}  # type: ignore[index]
    assert added == {("voce", "NEW-01"), ("voce", "AVV-05")}


def test_step_added_during_the_round_stays_in_the_past_round(reg: Path, docs: Path) -> None:
    r1 = collaudo.open_round(None)
    write_missions(docs, [mission("M01", [step("AVV-01"), step("AVV-05"), step("AVV-02")]), *MISSIONS[1:],
                          mission("M05", [step("AVV-02")])])
    collaudo.sync_additions(r1)
    write_missions(docs, MISSIONS)  # dopo il giro il repo torna com'era
    collaudo.open_round(None)
    past = {m.id: m for m in collaudo.missions(r1)}
    assert [s.voce for s in past["M01"].passi] == ["AVV-01", "AVV-05", "AVV-02"] and "M05" in past


def test_restart_adds_no_rows(reg: Path, docs: Path) -> None:
    r = collaudo.open_round(None)
    write_items(docs, [*ITEMS, item("NEW-01")])
    collaudo.sync_additions(r)
    collaudo.sync_additions(r)
    view.forget()  # come un riavvio: nessuna cache in memoria
    collaudo.sync_additions(r)
    assert len(_additions(reg, r)) == 1


def test_invalid_file_keeps_last_good_version(reg: Path, docs: Path) -> None:
    r = collaudo.open_round(None)
    write_missions(docs, [*MISSIONS, mission("M04", [step("AVV-01")])])
    assert "M04" in _ids(collaudo.missions(r))
    (docs / "missioni.json").write_text('[{"id": "M04", "rotto"', encoding="utf-8")
    assert "M04" in _ids(collaudo.missions(r))
    never = docs.parent / "mai-valido.json"
    never.write_text("non json", encoding="utf-8")
    assert view.load(never, "missione") == []


def test_duplicate_ids_make_the_repo_file_invalid(reg: Path, docs: Path) -> None:
    """Un id doppio nel repo: file non valido, resta l'ultima versione buona e `aggiunte.jsonl` non cresce."""
    r = collaudo.open_round(None)
    write_items(docs, [*ITEMS, item("NEW-01")])
    assert "NEW-01" in {i.id for i in collaudo.items(r)}
    write_items(docs, [*ITEMS, item("NEW-01"), item("NEW-02"), item("NEW-01", tolta=True)])
    ids = [i.id for i in collaudo.items(r)]
    assert ids.count("NEW-01") == 1 and "NEW-02" not in ids
    for _ in range(3):
        collaudo.sync_additions(r)
    assert [row["dati"]["id"] for row in _additions(reg, r)] == ["NEW-01"]  # type: ignore[index]
    write_missions(docs, [*MISSIONS, MISSIONS[0]])
    assert _ids(collaudo.missions(r)) == ["M01", "M02", "M03"]
    collaudo.sync_additions(r)
    assert len(_additions(reg, r)) == 1


def test_missing_missions_file_opens_the_round(reg: Path, docs: Path) -> None:
    (docs / "missioni.json").unlink()
    r = collaudo.open_round(None)
    assert not (reg / "giri" / r.cartella / "missioni.json").exists()
    assert collaudo.missions(r) == [] and len(collaudo.items(r)) == len(ITEMS)
    state = collaudo.mission_states(r)
    assert state == []


def test_record_after_repo_change_no_busy(reg: Path, docs: Path) -> None:
    collaudo.open_round(None)
    write_missions(docs, [*MISSIONS, mission("M04", [step("AVV-01")])])
    started = time.monotonic()
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"), missione="M04")
    assert time.monotonic() - started < 1.0


def test_repo_change_between_sync_and_lock(reg: Path, docs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Il repo cambia mentre si aspetta il blocco: la voce nuova finisce in `aggiunte.jsonl` prima dell'esito."""
    r = collaudo.open_round(None)
    original = lock.hold

    @contextlib.contextmanager
    def changing(base: Path) -> Iterator[None]:
        write_items(docs, [*ITEMS, item("NEW-02")])
        with original(base):
            yield

    monkeypatch.setattr(lock, "hold", changing)
    collaudo.record("capo", collaudo.AttemptIn(voce="NEW-02", esito="ok"))
    folder = reg / "giri" / r.cartella
    assert ("voce", "NEW-02") in {(row["tipo"], row["dati"]["id"]) for row in _additions(reg, r)}  # type: ignore[index]
    assert (folder / "aggiunte.jsonl").stat().st_mtime_ns <= (folder / "esiti.jsonl").stat().st_mtime_ns


def test_pure_reads_take_no_lock(reg: Path, docs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    r = collaudo.open_round(None)
    write_items(docs, [*ITEMS, item("NEW-03")])

    def refuse(_base: Path) -> None:
        raise AssertionError("lettura sotto il blocco")

    monkeypatch.setattr(lock, "hold", refuse)
    assert "NEW-03" in {i.id for i in collaudo.items(r)}
    assert _ids(collaudo.missions(r)) == ["M01", "M02", "M03"]
    assert len(collaudo.mission_states(r)) == 3
    assert store.missions(r) == collaudo.missions(r)
