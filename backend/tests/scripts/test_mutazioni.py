"""`scripts/mutazioni.py`: riconosce il test verde per il motivo sbagliato (errore 8) e l'elenco resta applicabile."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
_spec = importlib.util.spec_from_file_location("mutazioni", ROOT / "scripts" / "mutazioni.py")
assert _spec and _spec.loader
mutazioni = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mutazioni)

GUARD = "def status(user):\n    if user != 'admin':\n        return 403\n    return 404\n"
# il test «di sicurezza» guarda solo che la risposta non sia 200: passa anche senza la guardia (errore 8)
WEAK = "from app import status\n\ndef test_x():\n    assert status('altro') != 200\n"
STRONG = "from app import status\n\ndef test_x():\n    assert status('altro') == 403\n"


def _project(tmp_path: Path, test: str) -> list:  # type: ignore[type-arg]
    (tmp_path / "app.py").write_text(GUARD, encoding="utf-8", newline="\n")
    (tmp_path / "test_app.py").write_text(test, encoding="utf-8", newline="\n")
    return [mutazioni.Guard("8", "app.py", "if user != 'admin':", "if False:", "test_app.py")]


def test_8_a_test_green_for_the_wrong_reason_is_reported(tmp_path: Path) -> None:
    found = mutazioni.run(_project(tmp_path, WEAK), tmp_path)
    assert len(found) == 1 and "NON rilevata" in found[0]
    assert (tmp_path / "app.py").read_bytes() == GUARD.encode()


def test_8_a_good_test_detects_the_mutation_and_the_file_is_restored(tmp_path: Path) -> None:
    assert mutazioni.run(_project(tmp_path, STRONG), tmp_path) == []
    assert (tmp_path / "app.py").read_bytes() == GUARD.encode()


def test_a_broken_command_is_not_a_detection(tmp_path: Path) -> None:
    guards = _project(tmp_path, STRONG)
    assert mutazioni.run([guards[0]._replace(test="manca.py")], tmp_path) != []


def test_every_listed_guard_still_applies() -> None:
    for guard in mutazioni.GUARDS:
        text = (mutazioni.BACKEND / guard.file).read_text(encoding="utf-8")
        assert text.count(guard.original) == 1, (guard.file, guard.original)
        assert (mutazioni.BACKEND / guard.test.split("::")[0]).is_file(), guard.test


def test_an_interrupted_run_is_restored_at_the_next_start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    guards = _project(tmp_path, STRONG)
    real = mutazioni._pytest

    def killed(root: Path, tests: list[str]) -> int:
        if (root / "app.py").read_bytes() != GUARD.encode():
            raise KeyboardInterrupt
        return real(root, tests)

    monkeypatch.setattr(mutazioni, "_pytest", killed)
    monkeypatch.setattr(mutazioni, "_restore", lambda *_: None)  # come un processo ucciso: nessun `finally`
    with pytest.raises(KeyboardInterrupt):
        mutazioni.run(guards, tmp_path)
    assert (tmp_path / "app.py").read_bytes() != GUARD.encode()
    monkeypatch.undo()
    assert mutazioni.run(guards, tmp_path) == []
    assert (tmp_path / "app.py").read_bytes() == GUARD.encode()
    assert list(tmp_path.glob("*.mutazione")) == []


def test_a_file_changed_after_the_interruption_is_not_overwritten(tmp_path: Path) -> None:
    guards = _project(tmp_path, STRONG)
    (tmp_path / "app.py.mutazione").write_bytes(GUARD.encode())
    (tmp_path / "app.py").write_bytes(b"lavoro nuovo\n")
    found = mutazioni.run(guards, tmp_path)
    assert found and "app.py.mutazione" in found[0]
    assert (tmp_path / "app.py").read_bytes() == b"lavoro nuovo\n"


def test_parts_cover_every_guard_exactly_once() -> None:
    guards = mutazioni.GUARDS
    parts = [mutazioni.part(guards, f"{i}/3") for i in (1, 2, 3)]
    assert sorted(g.test for p in parts for g in p) == sorted(g.test for g in guards)
    assert mutazioni.part(guards, "") == guards
    with pytest.raises(ValueError):
        mutazioni.part(guards, "4/3")
