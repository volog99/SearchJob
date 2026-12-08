"""Collaudo (solo amministratore): voci e missioni versionate nel repo, esiti, passi, verdetti e PR in un registro su
file fuori dal repo.

Interfaccia: `registry`, `rounds`, `current_round`, `open_round`, `items`, `missions`, `sync_additions`, `groups`,
`begin`, `record`, `attempts`, `state`, `history`, `tail`, `save_shot`, `shot_file`, `monitor_rows`, `write_key`,
`key_ok`; missioni: `mission_states`, `record_verdict`, `verdicts`, `link_pr`, `pr_links`, `with_pr`, `revisions`;
git: `git.start`, `merged_prs`, `news`. Importa solo `core`, `monitor` (`since`, `MonitorEntry`) e librerie; niente
database. Nessun testo del registro va nei log, nel Monitor o all'AI.
"""

from searchjob.collaudo import git
from searchjob.collaudo.git import merged_prs, news
from searchjob.collaudo.key import HEADER as KEY_HEADER
from searchjob.collaudo.key import key_ok, write_key
from searchjob.collaudo.ledger import (
    NotADefect,
    link_pr,
    pr_links,
    revisions,
    verdicts,
    with_pr,
)
from searchjob.collaudo.lock import RegistryBusy
from searchjob.collaudo.schemas import Cause, Column, MissionId, Outcome, Severity
from searchjob.collaudo.schemas import CollaudoAttempt as Attempt
from searchjob.collaudo.schemas import CollaudoAttemptIn as AttemptIn
from searchjob.collaudo.schemas import CollaudoDefect as Defect
from searchjob.collaudo.schemas import CollaudoGit as Git
from searchjob.collaudo.schemas import CollaudoGroup as Group
from searchjob.collaudo.schemas import CollaudoItem as Item
from searchjob.collaudo.schemas import CollaudoItemState as ItemState
from searchjob.collaudo.schemas import CollaudoMission as Mission
from searchjob.collaudo.schemas import CollaudoMissionState as MissionState
from searchjob.collaudo.schemas import CollaudoPrLink as PrLink
from searchjob.collaudo.schemas import CollaudoPrLinkIn as PrLinkIn
from searchjob.collaudo.schemas import CollaudoRound as Round
from searchjob.collaudo.schemas import CollaudoStep as Step
from searchjob.collaudo.schemas import CollaudoStepState as StepState
from searchjob.collaudo.schemas import CollaudoTester as Tester
from searchjob.collaudo.schemas import CollaudoVerdict as Verdict
from searchjob.collaudo.schemas import CollaudoVerdictIn as VerdictIn
from searchjob.collaudo.shots import ShotNotImage, ShotTooLarge, save_shot, shot_file
from searchjob.collaudo.states import VerdictRefused, mission_states, record_verdict
from searchjob.collaudo.store import (
    ItemsUnavailable,
    NoRound,
    PastRound,
    RegistryUnavailable,
    StaleOffset,
    UnknownItem,
    UnknownShot,
    UnknownStep,
    attempts,
    begin,
    current_round,
    find_round,
    groups,
    history,
    items,
    missions,
    monitor_rows,
    open_round,
    record,
    registry,
    registry_path,
    rounds,
    state,
    sync_additions,
    tail,
)

__all__ = [
    "KEY_HEADER", "Attempt", "AttemptIn", "Cause", "Column", "Defect", "Git", "Group", "Item", "ItemState",
    "ItemsUnavailable", "Mission", "MissionId", "MissionState", "NoRound", "NotADefect", "Outcome", "PastRound", "PrLink",
    "PrLinkIn", "RegistryBusy", "RegistryUnavailable", "Round", "Severity", "ShotNotImage", "ShotTooLarge",
    "StaleOffset", "Step", "StepState", "Tester", "UnknownItem", "UnknownShot", "UnknownStep", "Verdict",
    "VerdictIn", "VerdictRefused", "attempts", "begin", "current_round", "find_round", "git", "groups", "history",
    "items", "key_ok", "link_pr", "merged_prs", "mission_states", "missions", "monitor_rows", "news",
    "open_round", "pr_links", "record", "record_verdict", "registry", "registry_path", "revisions", "rounds",
    "save_shot", "shot_file", "state", "sync_additions", "tail", "verdicts", "with_pr", "write_key",
]
