"""Filtri degli Annunci: stessi casi del frontend (fixture condivisa), così i due lati non divergono."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from searchjob.jobs.saved_filters import matches

FIXTURE = json.loads((Path(__file__).parents[3] / "frontend/tests/unit/fixtures/job-filters.json").read_text())
NOW = datetime.fromisoformat(FIXTURE["now"])
JOBS = {k: {**v, "created_at": datetime.fromisoformat(v["created_at"])} for k, v in FIXTURE["jobs"].items()}


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=lambda c: json.dumps(c["filters"]))
def test_filters_match_the_shared_cases(case: dict) -> None:
    assert sorted(k for k, job in JOBS.items() if matches(job, case["filters"], NOW)) == sorted(case["match"])
