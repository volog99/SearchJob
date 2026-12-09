"""Stati e gruppi delle missioni (spec missioni-collaudo, «Esiti di un passo» e «Stati della missione»). Si calcolano
solo qui: finestra e script li leggono già pronti da `GET /collaudo/missioni`.

Un passo si guarda nella sua colonna (`passi[].chi`); per una voce in più missioni contano solo le prove collegate
alla missione in `passi.jsonl`. Un verdetto vale se è successivo all'ultima prova che conta. Per lo stato e per il
gruppo vince la prima riga vera delle tabelle dello spec.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import get_args

from searchjob.collaudo import git, journal, ledger, lock, store
from searchjob.collaudo.schemas import (
    CollaudoAttempt,
    CollaudoMission,
    CollaudoMissionState,
    CollaudoRound,
    CollaudoStepState,
    CollaudoTester,
    CollaudoVerdict,
    CollaudoVerdictIn,
    Column,
    Merged,
    MissionGroup,
    MissionStatus,
)
from searchjob.core.config import settings

COLUMNS: tuple[Column, ...] = get_args(Column)
DONE = {"ok", "difetto", "saltata", "tolta"}
STOPPED = {"attesa", "bloccata"}


class VerdictRefused(Exception):
    """422: missione sconosciuta, tester fuori da `chi` o «È andata così» non ammesso. Il messaggio cita solo id."""


@dataclass
class _Facts:
    """Ciò che serve dal giro, letto una volta per tutte le missioni."""
    attempts: list[CollaudoAttempt]
    present: set[str]
    shared: set[str]
    linked: dict[tuple[str, int], str]
    links: dict[tuple[str, int], int | None]
    merged: dict[int, Merged] | None
    verdicts: dict[tuple[str, str], CollaudoVerdict]


@dataclass
class _Computed:
    status: MissionStatus
    steps: list[CollaudoStepState]
    counted: list[CollaudoAttempt]
    valid: dict[Column, bool]
    judges: list[Column]
    all_done: bool
    open_defect: bool


def _facts(r: CollaudoRound, mission_list: list[CollaudoMission]) -> _Facts:
    seen: dict[str, int] = {}
    for m in mission_list:
        for voce in {s.voce for s in m.passi}:
            seen[voce] = seen.get(voce, 0) + 1
    return _Facts(
        attempts=store.attempts(r),
        present={i.id for i in store.items(r) if not i.tolta},
        shared={v for v, n in seen.items() if n > 1},
        linked={(s.voce, s.prova): s.missione for s in ledger.step_links(r)},
        links=ledger.pr_links(r),
        merged=git.merged_prs(),
        verdicts={(v.missione, v.colonna): v for v in ledger.verdicts(r)},
    )


def _step_state(m: CollaudoMission, voce: str, column: Column, f: _Facts,
                counted: list[CollaudoAttempt]) -> CollaudoStepState:
    if voce not in f.present:
        return CollaudoStepState(voce=voce, colonna=column, stato="non_presente", fatto=False, di_turno=False)
    mine = [a for a in f.attempts if a.voce == voce and a.colonna == column
            and (voce not in f.shared or f.linked.get((a.voce, a.prova)) == m.id)]
    counted.extend(mine)
    if not mine:
        return CollaudoStepState(voce=voce, colonna=column, stato="vuoto", fatto=False, di_turno=False)
    last = ledger.with_pr(max(mine, key=lambda a: a.prova), f.links)
    pr = last.difetto.pr if last.difetto else None
    merged = f.merged.get(pr) if f.merged is not None and pr is not None else None
    status = "da_riprovare" if last.esito == "difetto" and merged is not None and last.dopo_pr != pr else last.esito
    return CollaudoStepState(voce=voce, colonna=column, stato=status, fatto=status in DONE, di_turno=False,
                             esito=last.esito, prova=last.prova, fine=last.fine, dopo_pr=last.dopo_pr, pr=pr,
                             pr_unita=merged, gravita=last.difetto.gravita if last.difetto else None,
                             titolo=last.difetto.titolo if last.difetto else None)


def _compute(m: CollaudoMission, f: _Facts) -> _Computed:
    counted: list[CollaudoAttempt] = []
    steps = [_step_state(m, s.voce, s.chi, f, counted) for s in m.passi]
    real = [s for s in steps if s.stato != "non_presente"]
    judges: list[Column] = list(m.chi) or list(COLUMNS)
    last_end = max((a.fine for a in counted), default=None)
    valid = {c: (v := f.verdicts.get((m.id, c))) is not None and (last_end is None or v.quando > last_end)
             for c in COLUMNS}
    valid_verdicts = [f.verdicts[(m.id, c)].verdetto for c in judges if valid[c]]
    retry = any(s.stato == "da_riprovare" for s in real)
    open_defect = any(s.stato == "difetto" for s in real)
    all_done = bool(real) and all(s.fatto for s in real)
    if retry and not open_defect:
        status: MissionStatus = "da_riprovare"
    elif "no" in valid_verdicts:
        status = "fallita"
    elif open_defect:
        status = "con_difetti"
    elif all_done and len(valid_verdicts) == len(judges) and all(v == "si" for v in valid_verdicts):
        status = "riuscita"
    elif all_done:
        status = "manca_verdetto"
    elif any(s.stato in STOPPED for s in real) and not any(s.stato == "vuoto" for s in real):
        status = "ferma"
    elif counted or any((m.id, c) in f.verdicts for c in COLUMNS):
        status = "in_corso"
    else:
        status = "da_fare"
    return _Computed(status, steps, counted, valid, judges, all_done, open_defect)


def _turn(steps: list[CollaudoStepState], column: Column) -> CollaudoStepState | None:
    """Passo di turno: il primo da riprovare con la PR `qui`, altrimenti il primo senza prova."""
    mine = [s for s in steps if s.colonna == column]
    return (next((s for s in mine if s.stato == "da_riprovare" and s.pr_unita == "qui"), None)
            or next((s for s in mine if s.stato == "vuoto"), None))


def _state(m: CollaudoMission, f: _Facts, viewer: Column) -> CollaudoMissionState:
    c = _compute(m, f)
    turns = {col: _turn(c.steps, col) for col in COLUMNS}
    github = any(s.stato == "da_riprovare" and s.pr_unita == "github" for s in c.steps)

    def has_work(col: Column) -> bool:
        verdict_due = c.status == "manca_verdetto" and col in c.judges and not c.valid[col]
        return turns[col] is not None or verdict_due or (col == "carlo" and github)

    group: MissionGroup
    if c.status in ("riuscita", "fallita"):
        group = "riuscite" if c.status == "riuscita" else "fallite"
    elif has_work(viewer):
        group = "tocca_a_te"
    elif has_work("carlo" if viewer == "capo" else "capo"):
        group = "tocca_altro"
    else:
        group = "ferme"
    steps = [s.model_copy(update={"di_turno": True}) if any(s is t for t in turns.values()) else s for s in c.steps]
    testers = [CollaudoTester(colonna=col, giudica=col in c.judges, verdetto=f.verdicts.get((m.id, col)),
                              valido=c.valid[col], di_turno=t.voce if (t := turns[col]) else None) for col in COLUMNS]
    return CollaudoMissionState(missione=m, stato=c.status, gruppo=group, si_ammesso=c.all_done and not c.open_defect,
                                passi=steps, colonne=testers)


def mission_states(r: CollaudoRound, column: Column | None = None) -> list[CollaudoMissionState]:
    """Stato, gruppo (per la colonna `column`, di serie quella del server), passi e verdetti di ogni missione."""
    mission_list = store.missions(r)
    f = _facts(r, mission_list)
    return [_state(m, f, column or settings.COLLAUDO_COLONNA) for m in mission_list]


def record_verdict(column: Column, data: CollaudoVerdictIn) -> CollaudoVerdict:
    """Verdetto della colonna del server, sotto il blocco. «No» sempre; «È andata così» solo con tutti i passi fatti
    e nessun difetto aperto. `quando` segue sempre l'ultima prova che conta, così vale anche allo stesso istante."""
    with lock.hold(store.registry()):
        r = store.current_for_write(data.giro)
        store._sync_locked(r)  # noqa: SLF001 - stessa regola di `record`: il blocco è già preso
        mission_list = store.missions(r)
        mission = next((m for m in mission_list if m.id == data.missione), None)
        if mission is None:
            raise VerdictRefused(f"La missione {data.missione} non è nel giro {r.numero}")
        computed = _compute(mission, _facts(r, mission_list))
        if column not in computed.judges:
            raise VerdictRefused(f"La missione {mission.id} non ha il verdetto della colonna {column}")
        if data.verdetto == "si" and (not computed.all_done or computed.open_defect):
            raise VerdictRefused(f"La missione {mission.id} ha passi non fatti o un difetto aperto: solo «No»")
        now = datetime.now(UTC)
        last_end = max((a.fine for a in computed.counted), default=None)
        if last_end is not None and now <= last_end:
            now = last_end + timedelta(microseconds=1)
        row = CollaudoVerdict(missione=mission.id, colonna=column, verdetto=data.verdetto, nota=data.nota, quando=now)
        journal.append(store.round_folder(r) / ledger.VERDICTS, [row])
    return row
