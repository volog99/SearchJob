import warnings
from pathlib import Path

import pytest
from alembic.script import ScriptDirectory

ALEMBIC = Path(__file__).resolve().parents[1] / "searchjob" / "alembic"


def _heads(folder: Path) -> list[str]:
    # un numero doppio è solo un avviso di Alembic: qui diventa un errore
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message=".*present more than once")
        return list(ScriptDirectory(str(folder)).get_heads())


def test_migrations_have_one_head_and_no_duplicate_numbers():
    assert len(_heads(ALEMBIC)) == 1


def test_duplicate_migration_number_is_detected(tmp_path):
    versions = tmp_path / "versions"
    versions.mkdir()
    for name in ("a", "b"):
        (versions / f"{name}.py").write_text('revision = "0001"\ndown_revision = None\n', encoding="utf-8")
    with pytest.raises(UserWarning):
        _heads(tmp_path)
