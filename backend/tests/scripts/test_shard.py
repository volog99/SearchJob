"""`tests/shard.py`: la suite divisa in parti per la CI non perde né duplica nessun test."""

from types import SimpleNamespace

import pytest

from tests import shard

ITEMS = [SimpleNamespace(nodeid=f"tests/{f}.py::t{k}") for f, size in
         (("a", 9), ("b", 5), ("c", 5), ("d", 3), ("e", 1), ("f", 1)) for k in range(size)]


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_every_test_runs_in_exactly_one_part_and_files_stay_whole(n: int) -> None:
    seen: list[str] = []
    for i in range(1, n + 1):
        keep, skip = shard.select(ITEMS, f"{i}/{n}")
        assert len(keep) + len(skip) == len(ITEMS)
        seen += [x.nodeid for x in keep]
    assert sorted(seen) == sorted(x.nodeid for x in ITEMS)


def test_parts_are_balanced() -> None:
    sizes = [len(shard.select(ITEMS, f"{i}/3")[0]) for i in (1, 2, 3)]
    assert max(sizes) - min(sizes) <= 4, sizes


def test_empty_value_keeps_everything(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PYTEST_PARTE", raising=False)
    assert shard.select(ITEMS) == (ITEMS, [])


@pytest.mark.parametrize("bad", ["x", "0/3", "4/3", "1/0", "1"])
def test_wrong_value_is_an_error(bad: str) -> None:
    with pytest.raises(ValueError):
        shard.select(ITEMS, bad)
