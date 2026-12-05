"""Copertura del registro degli errori (E1 «Errori mai più»): «automatico» solo se la regola cita un controllo che
esiste. Repo e tabella finti."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "copertura_errori.py"
spec = importlib.util.spec_from_file_location("copertura_errori", SCRIPT)
assert spec and spec.loader
copertura = importlib.util.module_from_spec(spec)
spec.loader.exec_module(copertura)

FILES = {
    "backend/tests/jobs/test_search.py": "def test_source_is_retried() -> None:\n    pass\n",
    "backend/tests/conftest.py": "@pytest.fixture(autouse=True)\ndef _no_real_web():\n    pass\n"
                                 "@pytest.fixture(autouse=True)\ndef db():\n    pass\n",
    "backend/searchjob/jobs/data/zones.yaml": "",
    "backend/searchjob/jobs/webpolicy.py": "def safe_get():\n    pass\n",
    "backend/pyproject.toml": '[tool.ruff.lint]\nselect = [\n    "S113", # timeout\n    "DTZ",\n    "B",\n]\n'
                              'ignore = [\n    "B008",  # motivo\n]\n',
    "frontend/biome.json": '{"linter": {"rules": {"suspicious": {"noConsole": "error", "noExplicitAny": "off"}}},'
                           ' "javascript": {"formatter": {"quoteStyle": "double"}}}',
    "scripts/commit.sh": "",
    "scripts/check.sh": "# non chiama scripts/commit.sh\nscripts/mypy.sh\n",
    "scripts/mypy.sh": "$py -I scripts/fine-riga.py\nscripts/client.sh --verifica\nscripts/setup_env.py\n",
    "scripts/setup_env.py": "",
    "scripts/controlla_errori.py": '"""Lo usa anche riunisci_errori.py."""\n',
    "scripts/riunisci_errori.py": "",
    "scripts/prepr.sh": "scripts/controlla_errori.py\n",
    "scripts/fine-riga.py": "",
    "scripts/client.sh": "",
    ".claude/hooks/agent_guard.py": "",
    "frontend/tests/unit/italian-text.test.ts": "",
    "scripts/mutate.sh": "",
    "scripts/avvio.sh": "",
    ".claude/agents/revisore-pr.md": "",
    ".github/workflows/check.yml": "",
}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    for name, text in FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("rule", [
    "Controllo: `backend/tests/jobs/test_search.py::test_source_is_retried`",
    "Si guarda `test_search.py`",
    "Controllo: `::test_source_is_retried`",
    "La rete è chiusa da `_no_real_web`",
    "Il test unitario `italian-text` blocca le etichette",
    "Regola ruff `S113`",
    "Regola ruff `DTZ005`",
    "Lint biome `noConsole`",
    "Verifica con `scripts/check.sh`",
    "Lo ferma `mypy.sh`.",
    "Lo ferma `fine-riga.py`",
    "Lo blocca l'hook `agent_guard`",
    "Lo blocca `.claude/hooks/agent_guard.py`",
    "La fixture `conftest.py::_no_real_web`",
    "Lo guarda `revisore-pr`",
    "Gira in `.github/workflows/check.yml`",
])
def test_existing_control_is_automatic(repo: Path, rule: str) -> None:
    assert copertura.Repo(repo).controls(rule)


@pytest.mark.parametrize("rule", [
    "Prima il test, poi il codice",
    "Si usa `jobs/webpolicy.py` con `safe_get`",
    "Controllo: `backend/tests/jobs/test_missing.py`",
    "Controllo: `backend/tests/jobs/test_search.py::test_not_there`",
    "Controllo: `scripts/missing.sh`",
    "Regola ruff `B008`",
    "Lint biome `noExplicitAny`",
    "Opzione biome `quoteStyle`",
    "Verifica con `scripts/mutate.sh <file>`",
    "Si usa `client.sh` e `commit.sh`",
    "Vedi `conftest.py`",
    "Si riuniscono con `riunisci_errori.py`",
    "Lo prepara `setup_env.py`",
    "Fase F2 e `avvio.sh`",
    "Mai usare `db` dentro i thread",
])
def test_no_existing_control_is_written(repo: Path, rule: str) -> None:
    assert copertura.Repo(repo).controls(rule) == []


def test_missing_citations(repo: Path) -> None:
    rule = "`jobs/data/zones.yaml`, `jobs/webpolicy.py`,`scripts/missing.sh`, `test_search.py::test_not_there`, `tests/*.spec.ts`"
    assert copertura.Repo(repo).missing(rule) == ["scripts/missing.sh", "test_search.py::test_not_there"]


def test_report_and_lists(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    registry = repo / "errori.md"
    registry.write_text(
        "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"
        "| 1 | Uno | Medio | T1 | Verifica con `check.sh` |\n"
        "| 2 | Due `a\\|b` | Grave | T1 | Solo `mutate.sh` |\n"
        "| 3 | Tre | Banale | T1 | `scripts/missing.sh` |\n", encoding="utf-8")
    assert copertura.main(["--file", str(registry)], repo) == 0
    out = capsys.readouterr().out
    assert "Voci: 3" in out
    assert "Automatiche: 1" in out
    assert "Scritte: 2 (Banale 1, Medio 0, Grave 1, Critico 0)" in out
    assert "Scritte con solo una procedura manuale: 1" in out
    copertura.main(["--file", str(registry), "--scritte"], repo)
    assert capsys.readouterr().out.splitlines() == [
        "2|Grave|Due `a\\|b`|Solo `mutate.sh`","3|Banale|Tre|`scripts/missing.sh`"]
    copertura.main(["--file", str(registry), "--inesistenti"], repo)
    assert capsys.readouterr().out == "3|scripts/missing.sh\n"
