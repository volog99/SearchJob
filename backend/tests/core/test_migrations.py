"""Catena delle migrazioni su un database vuoto (piano di stabilizzazione S3).

I test usano `create_all`, quindi senza questo controllo una migrazione rotta (o un modello cambiato senza
migrazione) si scoprirebbe solo all'avvio dell'app vera. Qui: base → head, schema uguale ai modelli
(`alembic check`), head → base, base → head.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from searchjob.core.config import settings

BACKEND = Path(__file__).parents[2]


def _config() -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "searchjob" / "alembic"))
    return cfg


def test_full_chain_up_check_down_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "catena.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{db.as_posix()}")  # mai il database dei test
    cfg = _config()
    command.upgrade(cfg, "head")
    assert db.stat().st_size > 0  # migrato proprio il file temporaneo
    command.check(cfg)  # solleva se i modelli e lo schema migrato non coincidono
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    command.check(cfg)
