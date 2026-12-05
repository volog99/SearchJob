"""Regola 57 (SB3): «oggi» per l'utente è `core.clock.today_rome()`. `datetime.now(UTC).date()` dà il giorno UTC,
sbagliato tra mezzanotte e l'1 (le 2 d'estate) a Roma, e ruff DTZ011 non lo vede."""

import ast
from pathlib import Path

SEARCHJOB = Path(__file__).resolve().parents[2] / "searchjob"

# Giorno UTC voluto, con il motivo. Una voce che non serve più fa fallire il test.
ALLOWED = {
    "jobs/sources/agency_jsonld.py": "la data della visita si confronta con il `lastmod` delle sitemap letto in UTC "
                                     "(`jsonld.utc_day`): col giorno di Roma, dopo mezzanotte, si perderebbero gli "
                                     "annunci cambiati nello stesso giorno UTC",
}


def utc_days(source: str) -> list[int]:
    """Righe con `<qualcosa>.now(...).date()` o `.utcnow().date()`."""
    lines = []
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "date"
                and isinstance(node.func.value, ast.Call) and isinstance(node.func.value.func, ast.Attribute)
                and node.func.value.func.attr in ("now", "utcnow")):
            lines.append(node.lineno)
    return sorted(lines)


def test_the_check_sees_every_form() -> None:
    bad = ("from datetime import UTC, datetime, timezone\nimport datetime as dt\n"
           "a = datetime.now(UTC).date()\nb = datetime.now(timezone.utc).date().isoformat()\n"
           "c = dt.datetime.now(tz=UTC).date()\nd = datetime.utcnow().date()\n")
    assert utc_days(bad) == [3, 4, 5, 6]
    good = ("from datetime import UTC, datetime\nfrom searchjob.core import clock\n"
            "a = clock.today_rome()\nb = datetime.now(UTC).astimezone(clock.ROME).date()\nc = datetime.now(UTC)\n")
    assert utc_days(good) == []  # falso positivo: il giorno a Roma e l'istante in UTC vanno bene


def test_no_utc_today_in_the_app() -> None:
    found = {}
    for path in sorted(SEARCHJOB.rglob("*.py")):
        rel = path.relative_to(SEARCHJOB).as_posix()
        if lines := utc_days(path.read_text(encoding="utf-8")):
            found[rel] = lines
    assert set(ALLOWED) <= set(found), "voce di ALLOWED che non serve più"
    wrong = {rel: lines for rel, lines in found.items() if rel not in ALLOWED}
    assert not wrong, f"giorno UTC al posto di clock.today_rome(): {wrong}"
