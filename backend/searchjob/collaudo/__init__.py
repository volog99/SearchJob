"""Collaudo (solo amministratore): voci versionate nel repo, esiti e prove in un registro su file fuori dal repo.

Interfaccia: `registry`, `rounds`, `current_round`, `open_round`, `items`, `groups`, `begin`, `record`, `state`,
`history`, `tail`, `save_shot`, `shot_file`, `monitor_rows`, `write_key`, `key_ok`. Importa solo `core`, `monitor`
(`since`, `MonitorEntry`) e librerie; niente database. Nessun testo del registro va nei log, nel Monitor o all'AI.
"""

from searchjob.collaudo.key import HEADER as KEY_HEADER
from searchjob.collaudo.key import key_ok, write_key
from searchjob.collaudo.lock import RegistryBusy
from searchjob.collaudo.schemas import Cause, Column, Outcome, Severity
from searchjob.collaudo.schemas import CollaudoAttempt as Attempt
from searchjob.collaudo.schemas import CollaudoAttemptIn as AttemptIn
from searchjob.collaudo.schemas import CollaudoDefect as Defect
from searchjob.collaudo.schemas import CollaudoGroup as Group
from searchjob.collaudo.schemas import CollaudoItem as Item
from searchjob.collaudo.schemas import CollaudoItemState as ItemState
from searchjob.collaudo.schemas import CollaudoRound as Round
from searchjob.collaudo.shots import ShotNotImage, ShotTooLarge, save_shot, shot_file
from searchjob.collaudo.store import (
    ItemsUnavailable,
    NoRound,
    RegistryUnavailable,
    StaleOffset,
    UnknownItem,
    UnknownShot,
    begin,
    current_round,
    find_round,
    groups,
    history,
    items,
    monitor_rows,
    open_round,
    record,
    registry,
    registry_path,
    rounds,
    state,
    tail,
)

__all__ = [
    "KEY_HEADER", "Attempt", "AttemptIn", "Cause", "Column", "Defect", "Group", "Item", "ItemState",
    "ItemsUnavailable", "NoRound", "Outcome", "RegistryBusy", "RegistryUnavailable", "Round", "Severity",
    "ShotNotImage", "ShotTooLarge", "StaleOffset", "UnknownItem", "UnknownShot", "begin", "current_round",
    "find_round", "groups", "history", "items", "key_ok", "monitor_rows", "open_round", "record", "registry",
    "registry_path", "rounds", "save_shot", "shot_file", "state", "tail", "write_key",
]
