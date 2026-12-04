"""Spezzatura delle pagine lunghe per NuExtract (spec estrazione locale §4, Pagine lunghe)."""

import pytest

from searchjob.jobs.sources import windows


@pytest.mark.parametrize("word", [1, 9, 400, 2799])
def test_longest_local_text_fits_in_three_windows(word: int) -> None:
    """Il taglio su uno spazio può accorciare ogni finestra di una sovrapposizione: `MAX_TEXT_LOCAL` ne tiene conto."""
    from searchjob.jobs.sources.extract_ai import MAX_TEXT_LOCAL

    text = " ".join(["x" * word] * (MAX_TEXT_LOCAL // (word + 1) + 2))[:MAX_TEXT_LOCAL]
    assert len(windows.split(text)) <= 3


def test_short_text_is_one_window() -> None:
    assert windows.split("Magazziniere a Bergamo", size=100, overlap=10) == ["Magazziniere a Bergamo"]
    assert windows.split("", size=100, overlap=10) == [""]


def test_long_text_overlaps_and_covers_everything() -> None:
    words = [f"parola{i:03d}" for i in range(300)]  # 300 parole da 10 caratteri più lo spazio
    text = " ".join(words)
    parts = windows.split(text, size=1000, overlap=200)
    assert len(parts) == 4
    assert all(len(p) <= 1000 for p in parts)
    for before, after in zip(parts, parts[1:], strict=False):
        assert before.split()[-1] in after  # la fine di una finestra ricompare all'inizio della successiva
        assert before[-150:].split()[1] in after.split()[:25]
    seen = {w for p in parts for w in p.split()}
    assert seen == set(words)  # nessuna parola persa né tagliata a metà


def test_window_never_cuts_a_word() -> None:
    text = "abcdefghij " * 50
    for part in windows.split(text.strip(), size=95, overlap=20):
        assert all(w == "abcdefghij" for w in part.split())


def test_text_without_spaces_still_progresses() -> None:
    parts = windows.split("x" * 250, size=100, overlap=20)
    assert "".join(p[20:] if i else p for i, p in enumerate(parts)) == "x" * 250
    assert len(parts) == 3


def test_default_window_is_about_8000_tokens() -> None:
    assert windows.WINDOW_CHARS == int(8_000 * windows.CHARS_PER_TOKEN)
    assert windows.OVERLAP_CHARS == int(windows.WINDOW_CHARS * windows.OVERLAP_RATE)
