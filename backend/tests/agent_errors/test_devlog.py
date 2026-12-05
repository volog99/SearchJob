"""Lettura di errori.md (spec Errori agenti §4): livello, righe malformate, file assente, file reale."""

from pathlib import Path

from searchjob.agent_errors import devlog

WITH_LEVEL = """# Registro

| # | Errore | Fase/Task | Regola applicata | Gravità |
|---|---|---|---|---|
| 1 | Test dopo il codice | F1 | Prima il test | Grave |
| 2 | Lint ripetuto | F2 | Prefisso `_` | |
| 3 | riga rotta | F2 |
| x | numero non valido | F2 | regola | Banale |
| 4 | Pipe `a|b` nel testo | F3 | Regola con pipe | critico |
| 5 | Pipe scritte `c\\|d` e x \\| y | F3 | Regola `T \\| None` | banale |
"""

OLD_FORMAT = """| # | Errore | Fase/Task | Regola applicata |
|---|---|---|---|
| 7 | Errore vecchio | F1 | Regola vecchia |
"""


def test_reads_rows_with_level_and_skips_malformed(tmp_path: Path) -> None:
    path = tmp_path / "errori.md"
    path.write_text(WITH_LEVEL, encoding="utf-8")
    log = devlog.read(path)
    by_number = {e.number: e for e in log.errors}
    assert by_number[1].severity == "grave" and by_number[1].rule == "Prima il test"
    assert by_number[2].severity == "medio"  # senza livello
    assert by_number[4].severity == "critico" and "a|b" in by_number[4].error
    assert by_number[5].error == "Pipe scritte `c|d` e x | y" and by_number[5].rule == "Regola `T | None`"
    assert set(by_number) == {1, 2, 4, 5}
    assert len(log.warnings) == 2 and not log.missing


def test_old_format_without_level_column(tmp_path: Path) -> None:
    path = tmp_path / "errori.md"
    path.write_text(OLD_FORMAT, encoding="utf-8")
    [err] = devlog.read(path).errors
    assert (err.number, err.severity, err.phase, err.rule) == (7, "medio", "F1", "Regola vecchia")


def test_missing_file_is_not_an_error(tmp_path: Path) -> None:
    log = devlog.read(tmp_path / "manca.md")
    assert log.errors == [] and log.missing


def test_cache_follows_modification_time(tmp_path: Path) -> None:
    path = tmp_path / "errori.md"
    path.write_text(OLD_FORMAT, encoding="utf-8")
    assert len(devlog.read(path).errors) == 1
    path.write_text(OLD_FORMAT + "| 8 | Altro | F2 | Altra |\n", encoding="utf-8")
    import os

    os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
    assert len(devlog.read(path).errors) == 2


def test_cache_sees_a_new_row_with_the_same_mtime_by_size(tmp_path: Path) -> None:
    """Come catalogo/files.py (errori 597 e 652): stesso mtime, dimensione diversa → si rilegge."""
    import os

    path = tmp_path / "errori.md"
    path.write_text(OLD_FORMAT, encoding="utf-8")
    before = path.stat().st_mtime_ns
    assert len(devlog.read(path).errors) == 1
    path.write_text(OLD_FORMAT + "| 8 | Altro | F2 | Altra |\n", encoding="utf-8")
    os.utime(path, ns=(before, before))  # due scritture nello stesso «tick» dell'orologio
    assert len(devlog.read(path).errors) == 2


def test_real_register_is_readable() -> None:
    log = devlog.read()
    assert len(log.errors) > 50 and not log.missing
    assert log.warnings == []  # nessuna riga saltata: scripts/controlla_errori.py tiene le colonne in ordine


def test_real_register_has_severity_column() -> None:
    text = devlog.DEV_LOG.read_text(encoding="utf-8")
    assert "| # | Errore | Gravità |" in text  # ogni riga nuova dichiara la gravità
    levels = {e.severity for e in devlog.read().errors}
    assert {"banale", "medio", "grave", "critico"} <= levels
