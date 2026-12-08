"""File nuovi del giro (`verdetti.jsonl`, `passi.jsonl`, `pr.jsonl`, `aggiunte.jsonl`): riga rotta saltata senza
testo nel log, due processi che scrivono insieme senza righe perse o mescolate, server vecchio che legge un giro con
i file nuovi (spec «Registro: file nuovi»)."""

import json
import logging
import multiprocessing
from pathlib import Path

import pytest

from searchjob import collaudo
from searchjob.collaudo import journal, ledger
from tests.collaudo.fakes import ITEMS, item, write_items

PER_PROCESS = 15
SPY = "SPIA-riga-rotta-5e1b"
FILES = ("esiti.jsonl", "passi.jsonl", "pr.jsonl", "verdetti.jsonl", "aggiunte.jsonl")


def _rows(folder: Path, name: str) -> list[dict[str, object]]:
    raw = (folder / name).read_bytes()
    assert raw.endswith(b"\n")  # ogni riga finisce con un a capo
    return [json.loads(line) for line in raw.split(b"\n")[:-1]]


def _write_all(registry: str, docs: str, count: int) -> None:
    """Processo figlio: prove legate a M01, PR collegate e verdetti, mentre il repo ha una voce nuova."""
    from searchjob.collaudo import store as child_store
    from searchjob.core.config import settings as child_settings

    child_settings.COLLAUDO_DIR = registry
    child_store.DOCS_DIR = Path(docs)
    for n in range(count):
        a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="difetto",
                                                       difetto=collaudo.Defect(gravita="medio")), missione="M01")
        collaudo.link_pr(collaudo.PrLinkIn(voce="AVV-01", prova=a.prova, pr=100 + n))
        collaudo.record_verdict("capo", collaudo.VerdictIn(missione="M01", verdetto="no"))


def test_two_processes_new_files_no_lost_or_mixed_rows(reg: Path, docs: Path) -> None:
    r = collaudo.open_round(None)
    write_items(docs, [*ITEMS, item("NEW-01")])
    ctx = multiprocessing.get_context("spawn")  # come su Windows anche su Linux: nessuno stato copiato dal padre
    procs = [ctx.Process(target=_write_all, args=(str(reg), str(docs), PER_PROCESS)) for _ in range(2)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=120)
        assert p.exitcode == 0
    folder = reg / "giri" / r.cartella
    rows = {name: _rows(folder, name) for name in FILES}
    total = 2 * PER_PROCESS
    assert sorted(row["prova"] for row in rows["esiti.jsonl"]) == list(range(1, total + 1))  # type: ignore[type-var]
    assert sorted(row["prova"] for row in rows["passi.jsonl"]) == list(range(1, total + 1))  # type: ignore[type-var]
    assert sorted(row["prova"] for row in rows["pr.jsonl"]) == list(range(1, total + 1))  # type: ignore[type-var]
    assert len(rows["verdetti.jsonl"]) == total
    quando = [row["quando"] for row in rows["verdetti.jsonl"]]
    assert len(set(quando)) == total  # nessun verdetto con lo stesso istante: l'ordine resta certo
    assert [row["dati"]["id"] for row in rows["aggiunte.jsonl"]] == ["NEW-01"]  # type: ignore[index]
    assert collaudo.mission_states(r)[0].stato == "fallita"


@pytest.mark.parametrize("name", ["verdetti.jsonl", "passi.jsonl", "pr.jsonl", "aggiunte.jsonl"])
def test_broken_line_skipped_without_text_in_log(reg: Path, docs: Path, name: str,
                                                 caplog: pytest.LogCaptureFixture) -> None:
    r = collaudo.open_round(None)
    write_items(docs, [*ITEMS, item("NEW-01")])  # una riga in `aggiunte.jsonl` prima di quella rotta
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="difetto",
                                                   difetto=collaudo.Defect(gravita="grave")), missione="M01")
    collaudo.link_pr(collaudo.PrLinkIn(voce="AVV-01", prova=a.prova, pr=7))
    collaudo.record_verdict("capo", collaudo.VerdictIn(missione="M01", verdetto="no"))
    path = reg / "giri" / r.cartella / name
    with path.open("ab") as f:
        f.write(f'{{"voce": "{SPY}", rotta\n'.encode())
    with caplog.at_level(logging.WARNING):
        assert len(collaudo.verdicts(r)) == 1
        assert len(ledger.step_links(r)) == 1
        assert collaudo.pr_links(r) == {("AVV-01", a.prova): 7}
        assert collaudo.mission_states(r)[0].stato == "fallita"
        assert "NEW-01" in {i.id for i in collaudo.items(r)}
        collaudo.sync_additions(r)  # la riga buona resta letta: nessun doppione
    assert SPY not in caplog.text and name in caplog.text
    assert journal.ends_with_newline(path)
    additions = (reg / "giri" / r.cartella / "aggiunte.jsonl").read_text(encoding="utf-8")
    assert additions.count('"NEW-01"') == 1


def test_old_server_reads_a_round_with_new_files(reg: Path, docs: Path) -> None:
    """Le funzioni di prima (stato e storia) ignorano i file nuovi del giro."""
    r = collaudo.open_round(None)
    write_items(docs, [*ITEMS, item("NEW-01")])
    a = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="difetto",
                                                   difetto=collaudo.Defect(gravita="grave")), missione="M01")
    collaudo.link_pr(collaudo.PrLinkIn(voce="AVV-01", prova=a.prova, pr=9))
    collaudo.record_verdict("capo", collaudo.VerdictIn(missione="M01", verdetto="no"))
    folder = reg / "giri" / r.cartella
    assert all((folder / name).exists() for name in FILES)
    state = {s.voce: s for s in collaudo.state(r)}
    assert state["AVV-01"].capo is not None and state["AVV-01"].capo.esito == "difetto"
    assert [h.prova for h in collaudo.history(r, "AVV-01")] == [a.prova]
