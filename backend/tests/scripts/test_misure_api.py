"""`scripts/misure_api.py`: misure «prima» della pulizia, con provider e dati finti (nessuna rete, nessun token)."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "misure_api.py"
spec = importlib.util.spec_from_file_location("misure_api", SCRIPT)
assert spec and spec.loader
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def test_percentile_p95_and_median() -> None:
    values = [float(i) for i in range(1, 101)]
    assert script.percentile(values, 95) == 95.0
    assert script.percentile(values, 50) == 50.0
    assert script.percentile([7.0], 95) == 7.0
    assert script.percentile([], 95) == 0.0  # nessun dato non rompe


def test_count_lines_by_folder_groups_first_level(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.py").write_text("1\n2\n3\n")
    (tmp_path / "a" / "y.py").write_text("1\n")
    (tmp_path / "top.md").write_text("1\n2\n")
    (tmp_path / "vuoto.txt").write_text("")
    counts = script.count_lines(["a/x.py", "a/y.py", "top.md", "vuoto.txt", "sparito.py"], tmp_path)
    assert counts == {"a": 4, ".": 2}  # il file sparito e il vuoto non rompono


def test_run_measures_everything_with_fake_data() -> None:
    result = script.run(calls=3, jobs=6)
    assert set(result) == {"search_s", "search_warm_s", "batch_s", "endpoints"}
    assert result["search_warm_s"] is None  # un solo giro: niente misura a caldo
    assert result["search_s"] >= 0 and result["batch_s"] >= 0
    assert {"/profiles/", "/profiles/{id}/jobs", "/settings/app"} <= set(result["endpoints"])
    for stats in result["endpoints"].values():
        assert stats["n"] == 3 and stats["p95_ms"] >= stats["median_ms"] >= 0
        assert stats["errors"] == 0


def test_run_warm_rounds_find_new_jobs_each_time() -> None:
    from sqlmodel import Session, col, select

    from searchjob.core.db import engine
    from searchjob.jobs.models import SearchRun

    result = script.run(calls=1, jobs=3, rounds=3)
    assert result["search_warm_s"] is not None and result["search_warm_s"] >= 0
    with Session(engine) as db:  # ogni giro trova annunci nuovi: la misura a caldo comprende i contatti
        news = db.exec(select(SearchRun.new).order_by(col(SearchRun.started_at).desc()).limit(3)).all()
    assert list(news) == [3, 3, 3]


def test_format_markdown_has_a_row_per_endpoint() -> None:
    result = {"search_s": 1.5, "batch_s": 0.25,
              "endpoints": {"/x": {"n": 50, "median_ms": 2.0, "p95_ms": 4.0, "errors": 0}}}
    text = script.format_markdown(result)
    assert "| /x | 50 | 2.0 | 4.0 | 0 |" in text and "1.50" in text


@pytest.mark.parametrize("bad", [0, -1])
def test_run_rejects_non_positive_calls(bad: int) -> None:
    with pytest.raises(ValueError):
        script.run(calls=bad, jobs=1)
