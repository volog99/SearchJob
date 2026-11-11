"""«Indaga» manda all'AI solo le righe del registro che riguardano l'azione (analisi S11)."""

from pathlib import Path

import pytest

from searchjob.actions import investigate
from searchjob.core import logs

LOG = """\
2026-11-11 10:00:01 INFO POST /api/v1/applications/abc/apply 500
Traceback (most recent call last):
  File "quick_apply.py", line 10, in apply
RuntimeError: invio non riuscito
2026-11-11 10:00:02 ERROR documento Carta_Giada_Verdoni.pdf non leggibile
2026-11-11 10:00:03 INFO GET /api/v1/profiles/xyz 200
Traceback (most recent call last):
  File "altro.py", line 3, in altro
ValueError: riga di un altro utente
"""


def test_only_lines_of_the_action(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "server.log"
    path.write_text(LOG, encoding="utf-8")
    monkeypatch.setattr(logs, "LOG_PATH", path)
    lines = investigate._log_lines("POST /api/v1/applications/{application_id}/apply")
    text = "\n".join(lines)
    assert "quick_apply.py" in text and "/api/v1/applications/abc/apply" in text
    assert "Giada" not in text and "altro utente" not in text


def test_no_log_file_no_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(logs, "LOG_PATH", tmp_path / "manca.log")
    assert investigate._log_lines("POST /api/v1/applications/{application_id}/apply") == []
