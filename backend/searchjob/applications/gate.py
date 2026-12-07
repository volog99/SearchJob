"""Cancello dell'invio in due tempi (spec 2026-12-07 §6.1) e interruttore dell'invio automatico (§6.3).

Contratto (tappa C0): tipi e firme. La logica di `pre` arriva in I1a, quella di `final` in I1b; fino ad allora
entrambe bloccano. `auto_send_enabled` resta spento finché I11 non registra tutti i pezzi."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.applications.stops import Block, StopCode
from searchjob.profiles import AnswerSource
from searchjob.settings.service import get_settings

# Pezzi che devono esserci prima di inviare da solo; li registra solo I11 (§6.3), le tappe consegnano il codice.
REQUIRED_PIECES: frozenset[str] = frozenset({"gate_final", "provenance", "resolve_exact", "selector_on_filled",
                                             "outcome", "preferite", "accensione"})
REGISTERED_PIECES: frozenset[str] = frozenset()


@dataclass(frozen=True)
class GateVerdict:
    """`ok=False` blocca, con i motivi e il codice. `needs_confirmation`: tutto pronto, ma decide il capo (codice
    `azienda_preferita`): non è un blocco, ma da solo non parte nulla."""
    ok: bool
    reasons: tuple[str, ...] = ()
    needs_confirmation: bool = False
    code: StopCode | None = None

    def __post_init__(self) -> None:
        if not self.ok and not self.reasons:
            raise ValueError("un blocco senza motivo non si vede")
        if (not self.ok or self.needs_confirmation) and self.code is None:
            raise ValueError("una fermata senza codice non si conta in «Andamento»")


def may_send(verdict: GateVerdict) -> bool:
    """Si invia da solo solo con un verdetto positivo che non chiede la conferma del capo."""
    return verdict.ok and not verdict.needs_confirmation


@dataclass(frozen=True)
class Filled:
    """Un campo compilato nel modulo, con la provenienza del valore (§6.1). I file non vanno mai all'AI."""
    canonical: str
    text: str
    source: AnswerSource
    ref: str  # da dove viene (come `Resolved.ref`); vuoto = nessuna prova, in «Da solo» blocca
    file: bool = False


# `before_submit(filled) -> Block | None` (§4.4): perché non cliccare, `None` = si clicca. Il cambio di firma nel
# codice esistente (`forms/run.py`, `forms/agent.py`) lo fa solo I1b.
BeforeSubmit = Callable[[list[Filled]], Block | None]


@dataclass(frozen=True)
class SendLimits:
    min_vote: int
    daily_cap: int
    per_site_gap_min: int  # minuti tra due invii allo stesso host
    company_wait_days: int  # giorni tra due candidature alla stessa azienda
    hours: tuple[int, int]  # ore permesse nei giorni feriali: dalle, alle


DEFAULT_LIMITS = SendLimits(min_vote=8, daily_cap=3, per_site_gap_min=20, company_wait_days=30, hours=(8, 19))

_NOT_READY = "Invio automatico non ancora disponibile: la candidatura resta da inviare a mano"


def pre(session: Session, profile: Any, app: Application, shown: Preview) -> GateVerdict:  # noqa: ARG001 - firma del contratto C0
    """Controlli prima di `send_preview` (§6.1, punti 1–7). Contratto (C0): blocca sempre; la logica è di I1a."""
    return GateVerdict(ok=False, reasons=(_NOT_READY,), code="altro")


def final(session: Session, app: Application, filled: list[Filled], *,  # noqa: ARG001 - firma del contratto C0
          auto: bool) -> Block | None:  # noqa: ARG001 - firma del contratto C0
    """Controllo subito prima del clic su «Invia» (§6.1): perché non cliccare, `None` = si clicca. Con
    `auto=True` (invio da solo) `source="somiglianza"` o un `ref` vuoto bloccano; un'azienda preferita dà
    `Block("azienda_preferita", …)`: serve la conferma del capo. Contratto (C0): non clicca mai; la logica è di I1b."""
    return Block(code="altro", reason=_NOT_READY)


def missing_pieces() -> frozenset[str]:
    return REQUIRED_PIECES - REGISTERED_PIECES


def auto_send_enabled(session: Session) -> bool:
    """Vero solo con tutti i pezzi registrati e «Da solo» acceso dal capo (§6.3). Ogni percorso che invia da
    solo lo controlla; gli invii manuali confermati dal capo no."""
    return not missing_pieces() and get_settings(session).auto_apply
