"""Codici di conferma degli invii MCP: monouso, a scadenza, ripuliti quando scadono."""

from datetime import timedelta

from searchjob.api.mcp_server import codes


def test_expired_codes_are_dropped_on_issue_and_take() -> None:
    codes.clear()
    codes.issue("candidatura:vecchia", "x", None, timedelta(seconds=-1))
    codes.issue("candidatura:nuova", "y", None, timedelta(minutes=10))
    assert "candidatura:vecchia" not in codes._entries
    codes.issue("sollecito:vecchio", "z", None, timedelta(seconds=-1))
    assert codes.take("candidatura:altra", "abcdefgh", "w") == (False, None)
    assert set(codes._entries) == {"candidatura:nuova"}


def test_kept_material_is_reusable_but_has_no_valid_code() -> None:
    codes.clear()
    codes.keep("candidatura:a", "x", {"lettera": 1}, timedelta(minutes=10))
    assert codes.reusable("candidatura:a", "x") == {"lettera": 1}
    assert codes.reusable("candidatura:a", "cambiato") is None
    assert codes.take("candidatura:a", "", "x") == (False, None)
    assert codes.take("candidatura:a", " ", "x") == (False, None)
    assert codes.reusable("candidatura:a", "x") == {"lettera": 1}
