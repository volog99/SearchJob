import pytest

from searchjob.ai.jsonutil import extract_json


def test_extract_json_from_fenced_block() -> None:
    assert extract_json('Ecco:\n```json\n{"a": 1, "b": "x}"}\n```\nfine') == {"a": 1, "b": "x}"}


def test_extract_json_strips_think_tags() -> None:
    assert extract_json('<think>ragiono {non json}</think>{"ok": true}') == {"ok": True}


def test_extract_json_with_prefix_text() -> None:
    assert extract_json('Risultato: {"n": [1, 2]} grazie') == {"n": [1, 2]}


def test_extract_json_truncated_raises() -> None:
    with pytest.raises(ValueError):
        extract_json('{"a": {"b": 1}')


def test_extract_json_top_level_array_raises() -> None:
    with pytest.raises(ValueError):
        extract_json("[1, 2]")
