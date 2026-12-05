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
