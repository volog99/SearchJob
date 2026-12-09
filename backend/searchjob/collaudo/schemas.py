"""Schemi del collaudo: voci e gruppi (dal repo), giri ed esiti (dal registro). Tutti chiusi (`extra="forbid"`).

I nomi delle classi hanno il prefisso `Collaudo` (regola 53: nel client generato un nome uguale a un altro modello
lo rinominerebbe); `__init__.py` le espone anche con i nomi brevi del piano (`Item`, `Attempt`…).
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Column = Literal["carlo", "capo"]
Outcome = Literal["ok", "difetto", "attesa", "bloccata", "saltata", "tolta"]
Severity = Literal["banale", "medio", "grave", "critico"]
Cause = Literal["app", "prova", "ambiente"]
Reason = Literal["prova", "riprova", "correzione"]
External = Literal["no", "AI", "AI-cloud", "rete", "INVIO", "CANC"]

ItemId = Annotated[str, Field(pattern=r"^[A-Z]+-\d{2,3}$")]
ShotName = Annotated[str, Field(pattern=r"^[0-9a-f]{16}\.webp$")]
PrNumber = Annotated[int, Field(ge=1, le=1_000_000)]


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CollaudoItem(_Closed):
    """Una voce di `docs/collaudo/voci.json` (formato della tappa F1)."""
    id: ItemId
    g: str
    pagina: str
    elemento: str
    tipo: str
    passi: list[str]
    atteso: str
    esterno: External
    api: str
    noti: str
    tolta: bool


class CollaudoGroup(_Closed):
    """Un gruppo di `docs/collaudo/gruppi.json`."""
    id: str
    nome: str
    ordine: int
    dati: str
    irreversibile: bool


class CollaudoDefect(_Closed):
    gravita: Severity | None = None
    causa: Cause | None = None
    titolo: str | None = Field(default=None, max_length=200)
    pr: PrNumber | None = None


class CollaudoAttemptIn(_Closed):
    """Ciò che chi prova manda: nessun campo obbligatorio oltre a voce ed esito."""
    voce: ItemId
    esito: Outcome
    nota: str | None = Field(default=None, max_length=2000)
    difetto: CollaudoDefect | None = None
    bloccata_da: ItemId | None = None
    dopo_pr: PrNumber | None = None
    screenshot: list[ShotName] = Field(default_factory=list, max_length=20)
    motivo: Reason = "prova"


class CollaudoAttempt(CollaudoAttemptIn):
    """Una riga di `esiti.jsonl`: il numero di prova è unico per voce (tutte e due le colonne)."""
    colonna: Column
    prova: int = Field(ge=1)
    inizio: datetime
    fine: datetime
    inizio_stimato: bool
    monitor_parziale: bool


class CollaudoRound(_Closed):
    """Un giro: `cartella` è `<numero>-<aaaammgg>` dentro `giri/`."""
    numero: int = Field(ge=1)
    cartella: str
    versione: str
    aperto: datetime
    hash_voci: str
    nota: str | None = Field(default=None, max_length=2000)


class CollaudoItemState(_Closed):
    """Ultima prova di ogni colonna per una voce."""
    voce: str
    carlo: CollaudoAttempt | None = None
    capo: CollaudoAttempt | None = None


# --- missioni (spec missioni-collaudo) ---------------------------------------------------------------------------

MissionId = Annotated[str, Field(pattern=r"^M\d{2,3}$")]
Verdict = Literal["si", "no"]
Merged = Literal["qui", "github"]
StepStatus = Literal["ok", "difetto", "da_riprovare", "attesa", "bloccata", "saltata", "tolta", "vuoto",
                     "non_presente"]
MissionStatus = Literal["da_riprovare", "fallita", "con_difetti", "riuscita", "manca_verdetto", "ferma", "in_corso",
                        "da_fare"]
MissionGroup = Literal["tocca_a_te", "tocca_altro", "ferme", "fallite", "riuscite"]


class CollaudoStep(_Closed):
    """Un passo di `docs/collaudo/missioni.json`: oltre a `voce` tutto ha un valore vuoto di serie."""
    voce: ItemId
    fare: str = ""
    atteso: str = ""
    monitor: str = ""
    non_si_annulla: str = ""
    rischio: bool = False
    fermati: str = ""
    chi: Column = "capo"


class CollaudoMission(_Closed):
    """Una missione di `docs/collaudo/missioni.json` (generato dalla guida). `chi` vuoto: tutte e due le colonne."""
    id: MissionId
    titolo: str = ""
    obiettivo: str = ""
    descrizione: str = ""
    chi: list[Column] = Field(default_factory=list)
    atteso: str = ""
    non_si_annulla: str = ""
    chiama_carlo: str = ""
    passi: list[CollaudoStep] = Field(default_factory=list)


class CollaudoAddedItem(_Closed):
    """Riga di `aggiunte.jsonl`: voce nuova o cambiata nel repo durante il giro."""
    tipo: Literal["voce"]
    dati: CollaudoItem


class CollaudoAddedMission(_Closed):
    tipo: Literal["missione"]
    dati: CollaudoMission


CollaudoAddition = Annotated[CollaudoAddedItem | CollaudoAddedMission, Field(discriminator="tipo")]


class CollaudoStepLink(_Closed):
    """Riga di `passi.jsonl`: la prova di una voce fatta da un passo di quella missione."""
    voce: ItemId
    prova: int = Field(ge=1)
    missione: MissionId


class CollaudoVerdictIn(_Closed):
    """«È andata così» (`si`) o «No» di una colonna; `giro`, se c'è, deve essere quello corrente (409)."""
    missione: MissionId
    verdetto: Verdict
    nota: str | None = Field(default=None, max_length=2000)
    giro: int | None = Field(default=None, ge=1)


class CollaudoVerdict(_Closed):
    """Riga di `verdetti.jsonl`: vale l'ultima per (missione, colonna)."""
    missione: MissionId
    colonna: Column
    verdetto: Verdict
    nota: str | None = Field(default=None, max_length=2000)
    quando: datetime


class CollaudoPrLinkIn(_Closed):
    """Collega (`pr`) o scollega (`null`) una PR a un difetto di qualunque colonna."""
    voce: ItemId
    prova: int = Field(ge=1)
    pr: PrNumber | None
    giro: int | None = Field(default=None, ge=1)


class CollaudoPrLink(_Closed):
    """Riga di `pr.jsonl`: vale l'ultima per (voce, prova), al posto di `difetto.pr`."""
    voce: ItemId
    prova: int = Field(ge=1)
    pr: PrNumber | None
    quando: datetime


class CollaudoStepState(_Closed):
    """Un passo nella sua colonna: nessun testo libero della prova (la nota resta nella scheda della voce)."""
    voce: str
    colonna: Column
    stato: StepStatus
    fatto: bool
    di_turno: bool
    esito: Outcome | None = None
    prova: int | None = None
    fine: datetime | None = None
    dopo_pr: int | None = None
    pr: int | None = None
    pr_unita: Merged | None = None
    gravita: Severity | None = None
    titolo: str | None = None


class CollaudoTester(_Closed):
    """Una colonna nella missione: se dà il verdetto, l'ultimo verdetto, se vale ancora e il suo passo di turno."""
    colonna: Column
    giudica: bool
    verdetto: CollaudoVerdict | None = None
    valido: bool = False
    di_turno: str | None = None


class CollaudoMissionState(_Closed):
    missione: CollaudoMission
    stato: MissionStatus
    gruppo: MissionGroup
    si_ammesso: bool  # il server accetterebbe «È andata così»: la finestra non rifà la regola
    passi: list[CollaudoStepState]
    colonne: list[CollaudoTester]


class CollaudoGit(_Closed):
    """PR unite (`qui`: nel codice che gira; `github`: solo su origin/main o in un HEAD non riavviato), commit nuovi
    su main e `riavvia` (HEAD cambiato dopo l'avvio). `None` senza git."""
    unite: dict[int, Merged] | None
    novita: int | None
    riavvia: bool
    da_riavviare: list[int] = []  # PR in HEAD ma non nel codice che gira
