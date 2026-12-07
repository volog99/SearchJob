"""Ricetta di un modulo di candidatura (spec invio automatico §4.3 e §5 «Chiave»): passi, campi e localizzatori
imparati per un ATS e un'azienda, con versioni e stato di fiducia.

Nella ricetta non entra mai un valore del profilo né un riferimento `[ref=eN]` dello snapshot: i localizzatori che
contengono un valore noto si scartano (`drop_values`), i riferimenti li rifiuta il modello. La ricetta è dell'utente
(`owner_id`): va via con lui, e il nome dell'azienda non resta nel database."""

import re
import uuid
from collections.abc import Iterable, Sequence
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob.applications.forms.drift import Element, fingerprint, known_patterns
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.forms.models import now as _now
from searchjob.jobs.sources.ats.detect import detect_ats

__all__ = ["FieldRule", "FormRecipe", "Locator", "RecipeStep", "current", "drop_values", "mark_relearn",
           "recipe_key", "record_confirmed", "save_version", "step_fingerprint", "steps_of"]

Status = Literal["nuova", "fidata", "da_reimparare"]
NO_ATS = "sito"  # siti senza ATS: il tenant è l'host
TRUSTED_AFTER = 2  # esiti «confermata» che rendono fidata una ricetta nuova
_REF = re.compile(r"\[ref=e\d+\]|\baria-ref\s*=", re.I)


class Locator(BaseModel):
    """Un modo di ritrovare l'elemento, in ordine di preferenza. `role`: `value` è il ruolo ARIA e `name` il nome
    accessibile; `label`, `text` e `css` usano solo `value`."""
    by: Literal["role", "label", "text", "css"]
    value: str = Field(min_length=1, max_length=300)
    name: str = Field(default="", max_length=300)

    @field_validator("value", "name")
    @classmethod
    def _no_snapshot_refs(cls, v: str) -> str:
        if _REF.search(v):
            raise ValueError("i riferimenti dello snapshot cambiano a ogni pagina e non si salvano")
        return v.strip()

    @model_validator(mode="after")
    def _not_blank(self) -> Locator:
        if not self.value or (self.by == "role" and not self.name):
            raise ValueError("localizzatore vuoto")
        return self


class FieldRule(BaseModel):
    canonical: str  # nome, email, cv, lettera… oppure il testo della domanda (risolta da `resolve`)
    role: str
    name: str
    kind: str
    required: bool
    options: list[str] = []
    locators: list[Locator] = Field(min_length=1)
    frame: list[str] = []  # percorso degli iframe
    mapped_by: Literal["regole", "banca", "llm"]


class RecipeStep(BaseModel):
    fields: list[FieldRule]
    advance: Locator
    end_signal: str
    fp_strict: str
    fp_seq: list[str]
    commits_on_advance: bool = True  # prudente: questo «Avanti» può già registrare la candidatura
    submit_request: str | None = None  # modello dell'URL della richiesta d'invio (§4.6)


def recipe_key(url: str | None) -> tuple[str, str] | None:
    """(ats, tenant) da `detect_ats`; per i siti senza ATS il tenant è l'host."""
    if found := detect_ats(url):
        return found
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    return (NO_ATS, host) if parts.scheme in ("http", "https") and host else None


def step_fingerprint(items: Iterable[Element], known: Iterable[str | None] = ()) -> tuple[str, list[str]]:
    """`fp_strict` e `fp_seq` di un passo, dallo snapshot preso prima di compilarlo (§5)."""
    return fingerprint(items, known)


def steps_of(row: FormRecipe) -> list[RecipeStep]:
    return [RecipeStep.model_validate(s) for s in row.steps]


def drop_values(locators: Sequence[Locator], known: Iterable[str | None]) -> list[Locator]:
    """Scarta i localizzatori che contengono un valore del profilo («Continua come Lucia Verdi», l'email…)."""
    patterns = known_patterns(known)
    return [loc for loc in locators if not any(rx.search(f"{loc.value} {loc.name}") for rx in patterns)]


def _prudent(steps: Iterable[RecipeStep]) -> list[dict[str, Any]]:
    return [s.model_copy(update={"commits_on_advance": True}).model_dump() for s in steps]


def current(session: Session, owner_id: uuid.UUID, ats: str, tenant: str, *, base: bool = False) -> FormRecipe | None:
    """Ultima versione della ricetta dell'azienda; con `base=True` quella di base dell'ATS (`tenant=""`)."""
    query = select(FormRecipe).where(FormRecipe.owner_id == owner_id, FormRecipe.ats == ats,
                                     FormRecipe.tenant == ("" if base else tenant))
    return session.exec(query.order_by(col(FormRecipe.version).desc())).first()


def save_version(session: Session, owner_id: uuid.UUID, ats: str, tenant: str,
                 steps: Sequence[RecipeStep]) -> FormRecipe:
    """Versione nuova (`previous_id` = la precedente), stato `nuova`, ogni passo di nuovo prudente
    (`commits_on_advance=True`). Due salvataggi insieme: il secondo prende il numero dopo."""
    for _ in range(3):
        last = current(session, owner_id, ats, tenant)
        row = FormRecipe(owner_id=owner_id, ats=ats, tenant=tenant, version=(last.version + 1) if last else 1,
                         previous_id=last.id if last else None, steps=_prudent(steps))
        session.add(row)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            continue
        session.refresh(row)
        return row
    raise RuntimeError("Non riesco a salvare la ricetta del modulo: riprova")


def _get(session: Session, recipe_id: uuid.UUID) -> FormRecipe:
    row = session.get(FormRecipe, recipe_id)
    if row is None:
        raise LookupError("Ricetta del modulo non trovata")
    return row


def record_confirmed(session: Session, recipe_id: uuid.UUID) -> FormRecipe:
    """Esito `confermata`: dopo `TRUSTED_AFTER` una ricetta nuova diventa fidata e parte senza conferma."""
    row = _get(session, recipe_id)
    ok_runs = row.ok_runs + 1
    row.ok_runs, row.last_ok_at, row.updated_at = ok_runs, _now(), _now()
    if row.status == "nuova" and ok_runs >= TRUSTED_AFTER:
        row.status = "fidata"
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def mark_relearn(session: Session, recipe_id: uuid.UUID) -> FormRecipe:
    """Un fallimento: `da_reimparare`, conteggio da capo e ogni «Avanti» di nuovo prudente (§4.3)."""
    row = _get(session, recipe_id)
    row.steps = _prudent(steps_of(row))
    row.status, row.ok_runs, row.updated_at = "da_reimparare", 0, _now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
