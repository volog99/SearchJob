"""Contratto di `core.extcache` (cache di dati pubblici esterni: Eurostat, VIES): durata scelta da chi legge,
voce scaduta ancora disponibile, file rovinati o disco che non scrive senza errori."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from searchjob.core import extcache

DAY = timedelta(days=1)


@pytest.fixture(autouse=True)
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(extcache, "ROOT", tmp_path / "cache")
    return tmp_path / "cache"


def test_a_missing_entry_is_none() -> None:
    assert extcache.read("eurostat", "it", max_age=DAY) is None


def test_written_value_is_read_back_and_the_age_is_chosen_by_the_reader() -> None:
    then = datetime.now(UTC) - timedelta(days=40)
    extcache.write("vies", "IT00000000000", {"valid": True}, now=then)
    short = extcache.read("vies", "IT00000000000", max_age=timedelta(days=30))
    long = extcache.read("vies", "IT00000000000", max_age=timedelta(days=365))
    assert short and long and short.value == long.value == {"valid": True}
    assert short.fresh is False and long.fresh is True and short.fetched_at == then


def test_keys_and_namespaces_do_not_mix_and_the_key_is_not_in_the_file_name(root: Path) -> None:
    extcache.write("vies", "IT00000000000", 1)
    extcache.write("vies", "../../fuori", 2)
    assert extcache.read("eurostat", "IT00000000000", max_age=DAY) is None
    other = extcache.read("vies", "../../fuori", max_age=DAY)
    assert other and other.value == 2
    files = [p for p in root.parent.rglob("*") if p.is_file()]
    assert len(files) == 2 and all(p.parent == root / "vies" for p in files)
    assert not any("00000000000" in p.name for p in files)


def test_a_bad_namespace_is_a_programming_error() -> None:
    with pytest.raises(ValueError):
        extcache.write("../x", "a", 1)


@pytest.mark.parametrize("text", ["", "{", "[]", "null", '{"value": 1}', '{"fetched_at": "ieri", "value": 1}',
                                  '{"fetched_at": "2026-01-01T00:00:00", "value": 1}'])
def test_a_damaged_file_is_like_a_missing_one(root: Path, text: str) -> None:
    extcache.write("eurostat", "it", 1)
    next(root.rglob("*.json")).write_text(text, encoding="utf-8")
    assert extcache.read("eurostat", "it", max_age=DAY) is None


def test_a_date_in_the_future_is_not_fresh() -> None:
    extcache.write("eurostat", "it", 1, now=datetime.now(UTC) + timedelta(days=3))
    entry = extcache.read("eurostat", "it", max_age=DAY)
    assert entry and entry.fresh is False


def test_a_disk_that_does_not_write_is_not_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setattr(extcache, "ROOT", blocker / "cache")  # la cartella non si può creare
    extcache.write("eurostat", "it", 1)
    assert extcache.read("eurostat", "it", max_age=DAY) is None
