"""Passi, verdetti e PR del giro (spec missioni-collaudo, «Registro»): lettura, collegamento delle PR e revisioni
per l'evento `cambiato` del flusso. Solo id, numeri e date, tranne la nota del verdetto (resta sul PC).

- `passi.jsonl`: prova fatta da un passo (la scrive `store.record` sotto il suo blocco);
- `verdetti.jsonl`: vale l'ultima riga per (missione, colonna) (la scrive `states.record_verdict`);
- `pr.jsonl`: vale l'ultima riga per (voce, prova) e sostituisce `difetto.pr`; `pr: null` scollega.
"""

from datetime import UTC, datetime
from pathlib import Path

from searchjob.collaudo import git, journal, lock, store
from searchjob.collaudo.schemas import (
    CollaudoAttempt,
    CollaudoDefect,
    CollaudoPrLink,
    CollaudoPrLinkIn,
    CollaudoRound,
    CollaudoStepLink,
    CollaudoVerdict,
)

VERDICTS = "verdetti.jsonl"
PRS = "pr.jsonl"


class NotADefect(Exception):
    def __init__(self, item_id: str, attempt: int) -> None:
        super().__init__(f"La prova {attempt} di {item_id} non c'è nel giro corrente o non è un difetto")


def step_links(r: CollaudoRound) -> list[CollaudoStepLink]:
    return journal.read(r, store.round_folder(r), store.STEPS, CollaudoStepLink.model_validate_json)


def verdicts(r: CollaudoRound) -> list[CollaudoVerdict]:
    """Tutti i verdetti del giro, in ordine di scrittura (vale l'ultimo per missione e colonna)."""
    return journal.read(r, store.round_folder(r), VERDICTS, CollaudoVerdict.model_validate_json)


def pr_links(r: CollaudoRound) -> dict[tuple[str, int], int | None]:
    """(voce, prova) -> PR collegata (None: scollegata), ultima riga per coppia."""
    rows = journal.read(r, store.round_folder(r), PRS, CollaudoPrLink.model_validate_json)
    return {(row.voce, row.prova): row.pr for row in rows}


def with_pr(a: CollaudoAttempt, links: dict[tuple[str, int], int | None]) -> CollaudoAttempt:
    """La prova con `difetto.pr` di `pr.jsonl`, se c'è una riga; senza `difetto` si crea `CollaudoDefect(pr=N)`."""
    key = (a.voce, a.prova)
    if key not in links:
        return a
    pr = links[key]
    if a.difetto is None and pr is None:
        return a
    defect = (a.difetto or CollaudoDefect()).model_copy(update={"pr": pr})
    return a.model_copy(update={"difetto": defect})


def link_pr(data: CollaudoPrLinkIn) -> CollaudoPrLink:
    """Collega o scollega una PR a un difetto di qualunque colonna, nel giro corrente (`PastRound` sul giro
    passato, `NotADefect` se la prova non c'è o non è un difetto)."""
    base = store.registry()
    with lock.hold(base):
        r = store.current_for_write(data.giro)
        found = next((a for a in store.attempts(r) if a.voce == data.voce and a.prova == data.prova), None)
        if found is None or found.esito != "difetto":
            raise NotADefect(data.voce, data.prova)
        row = CollaudoPrLink(voce=data.voce, prova=data.prova, pr=data.pr, quando=datetime.now(UTC))
        journal.append(store.round_folder(r) / PRS, [row])
    return row


def _stat(path: Path) -> str:
    try:
        stat = path.stat()
    except OSError:
        return "-"
    return f"{stat.st_mtime_ns}.{stat.st_size}"


def revisions(r: CollaudoRound) -> dict[str, str]:
    """Una versione per ogni `cosa` dell'evento `cambiato`: voci e missioni (file del repo e aggiunte), verdetti e
    PR (dimensione del jsonl), git (hash in memoria). Nessun processo, nessun testo."""
    folder = store.round_folder(r)
    current = store.current_round()
    docs = store.docs_dir() if current is not None and current.cartella == r.cartella else None
    added = journal.size(folder / "aggiunte.jsonl")
    return {
        "voci": f"{_stat(docs / 'voci.json') if docs else '-'}:{added}",
        "missioni": f"{_stat(docs / 'missioni.json') if docs else '-'}:{added}",
        "verdetti": str(journal.size(folder / VERDICTS)),
        "pr": str(journal.size(folder / PRS)),
        "git": git.state_hash(),
    }
