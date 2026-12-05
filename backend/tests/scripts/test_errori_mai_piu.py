"""E5 «mai più»: una voce nuova del registro cita un controllo esistente o si dichiara «[scritta: motivo]»; alla
chiusura le voci simili a una categoria già coperta si segnalano come RIPETUTO. Solo dati finti, più il registro vero."""

import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


controlla = _load("controlla_errori")
riunisci = _load("riunisci_errori")
HEAD = "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"
GOOD = "Il test `backend/tests/scripts/test_errori_mai_piu.py` lo ferma"


def _row(error: str, severity: str, rule: str, number: str = "1") -> str:
    return f"| {number} | {error} | {severity} | E5 | {rule} |\n"


def _folder(tmp_path: Path, rows: str, old: str = "") -> Path:
    path = tmp_path / "errori-e9.md"
    path.write_text(HEAD + rows, encoding="utf-8")
    (tmp_path / controlla.BASELINE).write_text(controlla.fingerprint(old) + "\n" if old else "", encoding="utf-8")
    return path


@pytest.mark.parametrize(("severity", "rule"), [
    ("Banale", GOOD),
    ("Grave", GOOD),
    ("Critico", GOOD),
    ("Banale", "Si rilegge a mano [scritta: è un giudizio]"),
    ("Medio", "Si rilegge a mano [scritta: è un giudizio]"),
])
def test_new_entry_with_control_or_written_tag_passes(tmp_path: Path, severity: str, rule: str) -> None:
    path = _folder(tmp_path, _row("Voce nuova", severity, rule))
    assert controlla.check_new([path]) == []


@pytest.mark.parametrize(("severity", "rule"), [
    ("Banale", "Si fa più attenzione"),
    ("Banale", "Il test `backend/tests/test_che_non_esiste.py` lo ferma"),
    ("Medio", "Si rilegge [scritta: ]"),
    ("Medio", "Si rilegge [scritta]"),
    ("Grave", "Si rilegge a mano [scritta: è un giudizio]"),
    ("Critico", "Si rilegge a mano [scritta: è un giudizio]"),
])
def test_new_entry_without_control_is_refused_with_the_fix(tmp_path: Path, severity: str, rule: str) -> None:
    path = _folder(tmp_path, _row("Voce nuova", severity, rule))
    [problem] = controlla.check_new([path])
    assert problem.startswith(f"{path}:3: ") and "controllo" in problem
    assert ("[scritta: motivo]" in problem) == (severity in ("Banale", "Medio"))


def test_historic_entry_stays_valid_after_renumbering(tmp_path: Path) -> None:
    path = _folder(tmp_path, _row("Voce  VECCHIA", "Medio", "Solo scritta", "999"), old="voce vecchia")
    assert controlla.check_new([path]) == []


@pytest.mark.parametrize("severity", ["Grave", "Critico"])
def test_historic_serious_entry_needs_a_control_unless_listed(tmp_path: Path, severity: str,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    path = _folder(tmp_path, _row("Voce vecchia", severity, "Solo scritta [scritta: motivo]"), old="voce vecchia")
    [problem] = controlla.check_new([path])
    assert f"una voce {severity} deve avere un controllo" in problem
    monkeypatch.setattr(controlla, "EXCEPTIONS", {controlla.fingerprint("voce vecchia")})
    assert controlla.check_new([path]) == []


def test_baseline_and_exceptions_do_not_grow() -> None:
    """Se questo test cade, l'elenco delle storiche o delle eccezioni è cambiato: si può solo togliere, e chi toglie
    aggiorna qui numero e impronta."""
    hashes = (controlla.FOLDER / controlla.BASELINE).read_text(encoding="utf-8").split()
    assert len(hashes) == 592
    assert hashlib.sha256("\n".join(hashes).encode()).hexdigest() == (
        "815f7a065b910ae1f616e4e5ff13eacc97706367a6b34c109a3c67fc841f8ff2")
    assert controlla.EXCEPTIONS <= {"ad339404cd4e472a"}


def test_missing_baseline_means_every_entry_is_new(tmp_path: Path) -> None:
    path = tmp_path / "errori.md"
    path.write_text(HEAD + _row("Voce", "Banale", "Niente"), encoding="utf-8")
    assert len(controlla.check_new([path])) == 1


def test_main_and_merge_refuse_a_new_entry_without_control(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _folder(tmp_path, _row("Voce nuova", "Banale", "Niente"))
    (tmp_path / "errori.md").write_text(HEAD, encoding="utf-8")
    assert controlla.main(tmp_path) == 1
    assert "errori-e9.md:3:" in capsys.readouterr().err
    with pytest.raises(ValueError, match=r"errori-e9\.md:3:"):
        riunisci.merge(tmp_path)
    assert (tmp_path / "errori-e9.md").exists()


def test_real_registry_respects_the_rule() -> None:
    assert (controlla.FOLDER / controlla.BASELINE).is_file()
    assert controlla.check_new(controlla.registry_files()) == []


@pytest.mark.parametrize(("error", "category"), [
    ("Un heredoc con barre rovesciate ha rotto il file", "Bash e Stop"),
    ("Una pipe a tail ha nascosto il test rosso prima del commit", "Bash e Stop"),
    ("Come la voce 624, di nuovo", "Bash e Stop"),
    ("Data mostrata con il fuso sbagliato: date.today() in UTC", "Date e fusi orari"),
])
def test_similar_entry_is_marked_repeated(error: str, category: str) -> None:
    found = riunisci.repeated(_row(error, "Banale", "Regola").strip())
    assert found and category in found[0]["categoria"]


def test_unrelated_entry_is_not_marked_repeated() -> None:
    assert riunisci.repeated(_row("Il consiglio sul modello non teneva conto della scheda video", "Medio",
                                  "Si misura prima di consigliare").strip()) == []


def test_every_category_points_to_existing_controls() -> None:
    categories = riunisci.categories()
    assert len(categories) == 11
    for category in categories:
        assert category["parole"] and category["voci"] and category["controlli"]
        for control in category["controlli"]:
            assert (ROOT / control).is_file(), control


def test_merge_reports_repeated_with_the_new_number(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "errori.md").write_text(HEAD + _row("Vecchia", "Banale", GOOD, "7"), encoding="utf-8")
    _folder(tmp_path, _row("Un heredoc con barre rovesciate ha rotto il file", "Banale", GOOD))
    (tmp_path / controlla.BASELINE).write_text(controlla.fingerprint("vecchia") + "\n", encoding="utf-8")
    assert riunisci.merge(tmp_path) == 1
    err = capsys.readouterr().err
    assert "RIPETUTO: voce 8" in err and "bash_guard.py" in err


def test_the_block_report_is_not_a_registry_file(tmp_path: Path) -> None:
    (tmp_path / "errori.md").write_text(HEAD, encoding="utf-8")
    report = tmp_path / "errori-mai-piu.md"
    report.write_text("| a | b |\n", encoding="utf-8")
    assert controlla.registry_files(tmp_path) == [tmp_path / "errori.md"]
    assert riunisci.merge(tmp_path) == 0 and report.exists()
