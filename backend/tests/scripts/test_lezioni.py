"""Lezioni per area (piano «errori mai più», E4): brevi, e lette dagli agenti solo per le aree dei file toccati."""

from pathlib import Path

import pytest

REPO = Path(__file__).parents[3]
LESSONS = REPO / "docs" / "ottimizzazione" / "lezioni"
AREAS = ("backend", "frontend", "e2e", "script", "ci", "progettazione")


def test_there_is_one_file_per_area_and_nothing_else() -> None:
    assert sorted(p.name for p in LESSONS.iterdir()) == sorted(f"{a}.md" for a in AREAS)


@pytest.mark.parametrize("area", AREAS)
def test_a_lesson_file_has_at_most_15_lines(area: str) -> None:
    lines = (LESSONS / f"{area}.md").read_text(encoding="utf-8").rstrip("\n").splitlines()
    assert 2 <= len(lines) <= 15, f"{area}.md: {len(lines)} righe, il massimo è 15 (raggruppa le regole)"


@pytest.mark.parametrize("agent", ["revisore-pr", "esecutore-tappa"])
def test_agents_read_only_the_lessons_of_the_touched_areas(agent: str) -> None:
    text = (REPO / ".claude" / "agents" / f"{agent}.md").read_text(encoding="utf-8")
    assert "docs/ottimizzazione/lezioni/" in text and "solo le lezioni delle aree dei file toccati" in text
