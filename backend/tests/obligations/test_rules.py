"""Calcolo delle scadenze NASpI e ADI dal YAML (spec Obblighi §2, §6, §7)."""

from datetime import date

from searchjob.obligations.rules import Support, load_rules, schedule
from searchjob.profiles.preferences import Preferences

TODAY = date(2026, 11, 10)


def test_naspi_deadlines_from_application_date() -> None:
    due = {d.key: d for d in schedule([Support(kind="naspi", domanda=date(2026, 11, 1))], set(), TODAY)}
    assert due["contatto_cpi"].due_on == date(2026, 11, 16) and due["contatto_cpi"].state == "da_fare"
    assert due["did"].state == "in_ritardo"  # il giorno della domanda è passato e non è segnato fatto
    assert due["convocazione_cpi"].uncertain and "siisl" not in due  # SIISL parte dall'inizio della prestazione


def test_done_and_undo_and_repeated_every_90_days() -> None:
    adi = Support(kind="adi", domanda=date(2026, 3, 1), psp=date(2026, 6, 1))
    due = schedule([adi], {("adi", "aggiornamento_cpi", date(2026, 8, 30))}, TODAY)
    updates = [d for d in due if d.key == "aggiornamento_cpi"]
    assert [u.due_on for u in updates] == [date(2026, 8, 30), date(2026, 11, 28)]
    assert updates[0].state == "fatto" and updates[1].state == "da_fare"
    undone = [d for d in schedule([adi], set(), TODAY) if d.key == "aggiornamento_cpi"]
    assert undone[0].state == "in_ritardo"


def test_empty_and_ended_supports() -> None:
    assert schedule([], set(), TODAY) == []
    assert schedule([Support(kind="naspi")], set(), TODAY) == []  # data di partenza mancante
    assert schedule([Support(kind="naspi", domanda=date(2026, 1, 1), fine=date(2026, 6, 30))], set(), TODAY) == []


def test_every_rule_has_an_official_source() -> None:
    for kind, rules in load_rules().items():
        for r in rules:
            assert r["fonte"].startswith("https://") and ("gov.it" in r["fonte"] or "inps.it" in r["fonte"]
                                                         or "normattiva.it" in r["fonte"]), (kind, r["chiave"])


def test_supports_never_reach_the_ai() -> None:
    prefs = Preferences.model_validate({"sostegni": [{"kind": "naspi", "domanda": "2026-11-01"}], "zone": "Bergamo"})
    assert "sostegni" not in prefs.for_ai() and prefs.for_ai()["zone"] == "Bergamo"
