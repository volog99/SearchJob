"""Stati e gruppi delle missioni (spec «Stati della missione»): tabella con precedenza, voce condivisa, passi per
colonna, verdetti superati, PR solo `github`, voce non presente, tutto vuoto."""

from pathlib import Path
from typing import Any

import pytest

from searchjob import collaudo
from searchjob.collaudo import git
from tests.collaudo.fakes import ITEMS, mission, step, write_items, write_missions

Action = tuple[Any, ...]


def _esito(col: str, voce: str, esito: str, pr: int | None = None, dopo_pr: int | None = None,
           missione: str | None = None) -> Action:
    return ("esito", col, voce, esito, pr, dopo_pr, missione)


def _verdetto(col: str, value: str) -> Action:
    return ("verdetto", col, value)


def _run(actions: list[Action], mission_id: str = "M02") -> None:
    for a in actions:
        if a[0] == "esito":
            _, col, voce, esito, pr, dopo_pr, missione = a
            defect = collaudo.Defect(pr=pr) if pr is not None else None
            collaudo.record(col, collaudo.AttemptIn(voce=voce, esito=esito, difetto=defect, dopo_pr=dopo_pr),
                            missione=missione)
        else:
            _, col, value = a
            collaudo.record_verdict(col, collaudo.VerdictIn(missione=mission_id, verdetto=value))


def _state(mission_id: str, column: str) -> collaudo.MissionState:
    r = collaudo.current_round()
    assert r is not None
    return next(s for s in collaudo.mission_states(r, column) if s.missione.id == mission_id)


@pytest.fixture
def opened(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(git, "merged_prs", lambda: {134: "qui", 200: "github"})
    collaudo.open_round(None)


# M02: AVV-02 del capo, DOC-10 di Carlo; verdetto di tutte e due. (azioni, stato, gruppo dal capo, gruppo da Carlo)
TABLE = {
    "1 da riprovare": ([_esito("capo", "AVV-02", "difetto", 134), _esito("carlo", "DOC-10", "ok")],
                       "da_riprovare", "tocca_a_te", "tocca_altro"),
    "2 fallita": ([_esito("capo", "AVV-02", "ok"), _esito("carlo", "DOC-10", "ok"), _verdetto("capo", "no")],
                  "fallita", "fallite", "fallite"),
    "3 con difetti": ([_esito("capo", "AVV-02", "difetto"), _esito("carlo", "DOC-10", "ok")],
                      "con_difetti", "ferme", "ferme"),
    "4 riuscita": ([_esito("capo", "AVV-02", "ok"), _esito("carlo", "DOC-10", "ok"), _verdetto("capo", "si"),
                    _verdetto("carlo", "si")], "riuscita", "riuscite", "riuscite"),
    "5 manca il verdetto": ([_esito("capo", "AVV-02", "ok"), _esito("carlo", "DOC-10", "saltata"),
                             _verdetto("capo", "si")], "manca_verdetto", "tocca_altro", "tocca_a_te"),
    "6 ferma": ([_esito("capo", "AVV-02", "attesa"), _esito("carlo", "DOC-10", "bloccata")],
                "ferma", "ferme", "ferme"),
    "7 in corso": ([_esito("capo", "AVV-02", "ok")], "in_corso", "tocca_altro", "tocca_a_te"),
    "8 da fare": ([], "da_fare", "tocca_a_te", "tocca_a_te"),
    # precedenza: vince la prima riga vera
    "1 prima di 2": ([_esito("capo", "AVV-02", "difetto", 134), _esito("carlo", "DOC-10", "ok"),
                      _verdetto("carlo", "no")], "da_riprovare", "tocca_a_te", "tocca_altro"),
    "2 prima di 3": ([_esito("capo", "AVV-02", "difetto"), _esito("carlo", "DOC-10", "ok"), _verdetto("carlo", "no")],
                     "fallita", "fallite", "fallite"),
    "3 prima di 1": ([_esito("capo", "AVV-02", "difetto", 134), _esito("carlo", "DOC-10", "difetto")],
                     "con_difetti", "tocca_a_te", "tocca_altro"),
    "6 solo senza passi vuoti": ([_esito("capo", "AVV-02", "attesa")], "in_corso", "tocca_altro", "tocca_a_te"),
}


@pytest.mark.parametrize("case", list(TABLE))
def test_state_table(opened: None, case: str) -> None:
    actions, status, capo_group, carlo_group = TABLE[case]
    _run(actions)
    capo, carlo = _state("M02", "capo"), _state("M02", "carlo")
    assert (capo.stato, carlo.stato) == (status, status)
    assert (capo.gruppo, carlo.gruppo) == (capo_group, carlo_group)


def test_retry_failing_again_stays_open_defect(opened: None) -> None:
    _run([_esito("capo", "AVV-02", "difetto", 134), _esito("capo", "AVV-02", "difetto", 134, dopo_pr=134)])
    s = _state("M02", "capo")
    assert s.stato == "con_difetti" and s.passi[0].stato == "difetto" and s.passi[0].fatto is True
    assert s.si_ammesso is False  # la finestra spegne «È andata così» senza rifare la regola


def test_yes_not_allowed_with_steps_left_and_no_defect(opened: None) -> None:
    _run([_esito("capo", "AVV-02", "ok")])  # il passo di Carlo è vuoto, nessun difetto
    s = _state("M02", "capo")
    assert [p.stato for p in s.passi] == ["ok", "vuoto"] and s.si_ammesso is False


def test_retry_step_not_counted_as_done(opened: None) -> None:
    _run([_esito("capo", "AVV-02", "difetto", 134)])
    s = _state("M02", "capo")
    assert s.passi[0].stato == "da_riprovare" and s.passi[0].fatto is False and s.passi[0].pr_unita == "qui"
    assert next(t for t in s.colonne if t.colonna == "capo").di_turno == "AVV-02"


def test_wait_never_becomes_retry(opened: None) -> None:
    """Requisito 14: «in attesa» con `dopo_pr` di una PR unita resta in attesa."""
    _run([_esito("capo", "AVV-02", "attesa", dopo_pr=134)])
    assert _state("M02", "capo").passi[0].stato == "attesa"


def test_shared_item_counts_only_linked_attempts(opened: None) -> None:
    """AVV-05 è in M01 e in M03 (come CAND-44): una prova collegata a M01 non fa il passo di M03."""
    _run([_esito("capo", "AVV-05", "ok", missione="M01")])
    assert _state("M01", "capo").passi[1].stato == "ok"
    assert _state("M03", "capo").passi[0].stato == "vuoto"
    _run([_esito("capo", "AVV-05", "ok")])  # da «Tutte le voci», senza missione: non conta per nessuna delle due
    assert _state("M03", "capo").passi[0].stato == "vuoto"


def test_carlo_step_counts_only_carlo_attempts(opened: None) -> None:
    _run([_esito("capo", "DOC-10", "ok")])
    s = _state("M02", "capo")
    assert s.passi[1].stato == "vuoto" and s.passi[1].colonna == "carlo"


def test_verdict_superseded_by_retry(opened: None) -> None:
    _run([_esito("capo", "AVV-02", "ok"), _esito("carlo", "DOC-10", "ok"), _verdetto("capo", "si"),
          _verdetto("carlo", "si")])
    assert _state("M02", "capo").stato == "riuscita"
    _run([_esito("capo", "AVV-02", "ok")])
    s = _state("M02", "capo")
    assert s.stato == "manca_verdetto" and all(not t.valido for t in s.colonne) and s.si_ammesso is True


def test_verdict_not_superseded_by_carlo_on_capo_step(opened: None) -> None:
    """Una prova di Carlo su AVV-02 (passo del capo) non conta per il passo, quindi non supera i verdetti."""
    _run([_esito("capo", "AVV-02", "ok"), _esito("carlo", "DOC-10", "ok"), _verdetto("capo", "si"),
          _verdetto("carlo", "si"), _esito("carlo", "AVV-02", "difetto")])
    assert _state("M02", "capo").stato == "riuscita"


def test_yes_refused_with_open_defect_or_missing_steps(opened: None) -> None:
    _run([_esito("capo", "AVV-02", "difetto")])
    with pytest.raises(collaudo.VerdictRefused):
        _run([_verdetto("capo", "si")])
    _run([_verdetto("capo", "no")])  # «No» sempre
    assert _state("M02", "capo").stato == "fallita"


def test_tester_outside_chi_refused(opened: None) -> None:
    with pytest.raises(collaudo.VerdictRefused):
        collaudo.record_verdict("carlo", collaudo.VerdictIn(missione="M01", verdetto="no"))


def test_pr_only_github(opened: None) -> None:
    """PR solo su `origin/main`: dal capo «Tocca a Carlo», da Carlo «Tocca a te»; non è il passo di turno."""
    _run([_esito("capo", "AVV-02", "difetto", 200), _esito("carlo", "DOC-10", "ok")])
    capo, carlo = _state("M02", "capo"), _state("M02", "carlo")
    assert capo.stato == "da_riprovare" and capo.passi[0].pr_unita == "github"
    assert (capo.gruppo, carlo.gruppo) == ("tocca_altro", "tocca_a_te")
    assert all(t.di_turno is None for t in capo.colonne)


def test_item_not_present(reg: Path, docs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_missions(docs, [mission("M09", [step("AVV-01"), step("ZZZ-99")])])
    collaudo.open_round(None)
    _run([_esito("capo", "AVV-01", "ok")])
    s = _state("M09", "capo")
    assert [p.stato for p in s.passi] == ["ok", "non_presente"] and s.stato == "manca_verdetto"


def test_all_empty(reg: Path, docs: Path) -> None:
    write_items(docs, ITEMS)
    write_missions(docs, [mission("M01", [])])
    collaudo.open_round(None)
    s = _state("M01", "capo")
    assert (s.stato, s.passi) == ("da_fare", [])
    assert s.gruppo == "ferme"  # nessun passo di turno, nessun verdetto da dare


def test_capo_only_mission_stopped_is_in_stopped_group(opened: None) -> None:
    _run([_esito("capo", "AVV-01", "attesa"), _esito("capo", "AVV-05", "bloccata", missione="M01")])
    for column in ("capo", "carlo"):
        s = _state("M01", column)
        assert (s.stato, s.gruppo) == ("ferma", "ferme")


def test_without_git_nothing_to_retry(reg: Path, docs: Path) -> None:
    collaudo.open_round(None)
    _run([_esito("capo", "AVV-02", "difetto", 134)])
    s = _state("M02", "capo")
    assert s.passi[0].stato == "difetto" and s.passi[0].pr == 134 and s.passi[0].pr_unita is None
