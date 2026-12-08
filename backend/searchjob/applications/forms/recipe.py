"""Ricetta di un modulo di candidatura (spec invio automatico §4.3 e §5 «Chiave»): passi, campi e localizzatori
imparati per un ATS e un'azienda, con versioni e stato di fiducia.

Nella ricetta non entra mai un valore del profilo né un riferimento `[ref=eN]` dello snapshot: `save_version` toglie
i valori noti da nomi, domande, opzioni, segnali e impronta, scarta i localizzatori che li contengono e rifiuta il
passo che senza di loro non si ritrova; i riferimenti li rifiuta il modello. Il `tenant` salva lo slug dell'azienda
(Greenhouse, Lever…) o l'host del sito: dice dove ci si è candidati, per questo la ricetta è dell'utente
(`owner_id`), si legge solo con il suo id e va via con lui."""

import re
import uuid
from collections.abc import Iterable, Sequence
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob.applications.forms.drift import (
    CONTACTS,
    SHAPES,
    Element,
    fingerprint,
    known_patterns,
    scrub_seq,
    seq_hash,
)
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.forms.models import now as _now

__all__ = ["FieldRule", "FormRecipe", "Locator", "RecipeStep", "confirm_mapping", "current", "drop_values", "mark_relearn",
           "pending_mapping",
           "recipe_key", "record_confirmed", "save_version", "seq_hash", "step_fingerprint", "step_for", "steps_of"]

Status = Literal["nuova", "fidata", "da_reimparare"]
NO_ATS = "sito"  # siti senza ATS: il tenant è l'host
TRUSTED_AFTER = 2  # esiti «confermata» che rendono fidata una ricetta nuova
QUIET_RUNS = 2  # corse consecutive con tutti i segnali che liberano un passo da `commits_on_advance` (§4.3)
_REF = re.compile(r"\[ref=(?:f\d+)?e\d+\]|\baria-ref\s*=", re.I)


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
    key: str = ""  # la voce del campo in `fp_seq` (`drift.entry`): ritrova il campo dopo una deriva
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
    quiet_runs: int = 0  # corse `confermata` consecutive con tutti i segnali «non registra» (§4.3)


def recipe_key(url: str | None, detected: tuple[str, str] | None) -> tuple[str, str] | None:
    """(ats, tenant): `detected` è il risultato di `detect_ats(url)`, che il chiamante prende dall'interfaccia
    pubblica di `jobs` (confini tra moduli, `tests/test_boundaries.py`); per i siti senza ATS il tenant è l'host."""
    if detected:
        return detected
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    return (NO_ATS, host) if parts.scheme in ("http", "https") and host else None


def step_fingerprint(items: Iterable[Element], known: Iterable[str | None] = ()) -> tuple[str, list[str]]:
    """`fp_strict` e `fp_seq` di un passo, dallo snapshot preso prima di compilarlo (§5)."""
    return fingerprint(items, known)


class HasSteps(Protocol):
    """`FormRecipe` o ciò che ne fa le veci (`replay.RecipeLike`): i passi, come dizionari o `RecipeStep`."""

    @property
    def steps(self) -> Sequence[Any]: ...


def steps_of(row: HasSteps) -> list[RecipeStep]:
    return [RecipeStep.model_validate(s) for s in row.steps]


def drop_values(locators: Sequence[Locator], known: Iterable[str | None]) -> list[Locator]:
    """Scarta i localizzatori che contengono un valore del profilo («Continua come Lucia Verdi») o un contatto
    riconoscibile dalla forma (email, telefono, indirizzo web), anche se non è tra i valori noti."""
    patterns = _patterns(known)
    return [loc for loc in locators if not any(rx.search(f"{loc.value} {loc.name}") for rx in patterns)]


def step_for(row: HasSteps, fp_strict: str, index: int | None = None) -> RecipeStep | None:
    """Il passo con questa impronta (a parità, quello all'indice); l'indice da solo vale solo di riserva, quando
    l'impronta non corrisponde a nessun passo (deriva: chi chiama confronta `fp_seq`)."""
    steps = steps_of(row)
    at = steps[index] if index is not None and 0 <= index < len(steps) else None
    if at is not None and at.fp_strict == fp_strict:
        return at
    return next((s for s in steps if s.fp_strict == fp_strict), at)


def _without_values(step: RecipeStep, known: Iterable[str | None]) -> RecipeStep:
    """Il passo senza valori del profilo; `ValueError` se un campo o l'«Avanti» si ritrovano solo grazie a loro."""
    known = list(known)
    patterns = _patterns(known)  # mai vuoto: anche senza valori noti si tolgono i contatti per la loro forma

    def text(value: str, rxs: Sequence[re.Pattern[str]] = patterns) -> str:
        for rx in rxs:
            value = rx.sub(" ", value)
        return " ".join(value.split())

    def request(url: str) -> str:  # il modello dell'URL resta un URL: via solo email, telefoni e valori noti
        for rx in (*known_patterns(known), *CONTACTS):
            url = rx.sub("", url)
        return url

    refused = "Il modulo si ritrova solo con un dato del profilo: la ricetta non si salva"
    rules = []
    for rule in step.fields:
        locators = drop_values(rule.locators, known)
        canonical = text(rule.canonical)
        if not locators or not canonical:
            raise ValueError(refused)
        rules.append(rule.model_copy(update={
            "key": scrub_seq([rule.key], known)[0] if rule.key else "", "canonical": canonical,
            "name": text(rule.name), "options": [o for o in rule.options if not any(rx.search(o) for rx in patterns)],
            "frame": [text(f) for f in rule.frame], "locators": locators}))
    if not drop_values([step.advance], known):
        raise ValueError(refused)
    fp_seq = scrub_seq(step.fp_seq, known)
    return step.model_copy(update={
        "fields": rules, "end_signal": text(step.end_signal), "fp_seq": fp_seq,
        "fp_strict": seq_hash(fp_seq) if fp_seq != step.fp_seq else step.fp_strict,
        "submit_request": request(step.submit_request) if step.submit_request else step.submit_request})


def _patterns(known: Iterable[str | None]) -> list[re.Pattern[str]]:
    return [*known_patterns(known), *SHAPES]


def _prudent(steps: Iterable[RecipeStep]) -> list[dict[str, Any]]:
    return [s.model_copy(update={"commits_on_advance": True, "quiet_runs": 0}).model_dump() for s in steps]


def current(session: Session, owner_id: uuid.UUID, ats: str, tenant: str, *, base: bool = False) -> FormRecipe | None:
    """Ultima versione della ricetta dell'azienda; con `base=True` quella di base dell'ATS (`tenant=""`)."""
    query = select(FormRecipe).where(FormRecipe.owner_id == owner_id, FormRecipe.ats == ats,
                                     FormRecipe.tenant == ("" if base else tenant))
    return session.exec(query.order_by(col(FormRecipe.version).desc())).first()


def save_version(session: Session, owner_id: uuid.UUID, ats: str, tenant: str, steps: Sequence[RecipeStep], *,
                 known: Iterable[str | None] = ()) -> FormRecipe:
    """Versione nuova (`previous_id` = la precedente), stato `nuova`, ogni passo di nuovo prudente
    (`commits_on_advance=True`), senza i valori `known` del profilo. Due salvataggi insieme: il secondo prende il
    numero dopo."""
    known = list(known)
    clean = _prudent(_without_values(s, known) for s in steps)  # prima di scrivere: un rifiuto non lascia righe
    for _ in range(3):
        last = current(session, owner_id, ats, tenant)
        row = FormRecipe(owner_id=owner_id, ats=ats, tenant=tenant, version=(last.version + 1) if last else 1,
                         previous_id=last.id if last else None, steps=clean)
        session.add(row)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            continue
        session.refresh(row)
        return row
    raise RuntimeError("Non riesco a salvare la ricetta del modulo: riprova")


def pending_mapping(row: FormRecipe) -> list[tuple[str, str]]:
    """I campi (nome, canonico) collegati dall'AI che il capo non ha ancora confermato: con almeno uno, la ricetta
    `nuova` non si riesegue da sola (§4.3, scelta 1C)."""
    if row.status != "nuova":
        return []
    return [(f.name, f.canonical) for s in steps_of(row) for f in s.fields if f.mapped_by == "llm"]


def confirm_mapping(session: Session, owner_id: uuid.UUID, recipe_id: uuid.UUID) -> FormRecipe:
    """Il sì del capo, una volta sola: i collegamenti dell'AI valgono da qui come quelli della banca."""
    row = _get(session, owner_id, recipe_id)
    steps = steps_of(row)
    for s in steps:
        s.fields = [f.model_copy(update={"mapped_by": "banca"}) if f.mapped_by == "llm" else f for f in s.fields]
    row.steps, row.updated_at = [s.model_dump() for s in steps], _now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _get(session: Session, owner_id: uuid.UUID, recipe_id: uuid.UUID) -> FormRecipe:
    row = session.exec(select(FormRecipe).where(FormRecipe.id == recipe_id, FormRecipe.owner_id == owner_id)).first()
    if row is None:
        raise LookupError("Ricetta del modulo non trovata")
    return row


def _quiet(steps: list[RecipeStep], quiet: Sequence[bool], submit_request: str | None,
           known: Iterable[str | None]) -> list[dict[str, Any]]:
    """Un passo diventa libero (`commits_on_advance=False`) dopo `QUIET_RUNS` corse consecutive con tutti i segnali;
    un segnale mancato lo riporta prudente e azzera il conteggio (§4.3)."""
    out = []
    for i, s in enumerate(steps):
        ok = i < len(quiet) and quiet[i]
        runs = s.quiet_runs + 1 if ok else 0
        out.append(s.model_copy(update={"quiet_runs": runs, "commits_on_advance": not (ok and runs >= QUIET_RUNS)}))
    if out and submit_request and not out[-1].submit_request:  # il primo modello imparato, senza valori
        for rx in (*known_patterns(known), *CONTACTS):
            submit_request = rx.sub("", submit_request)
        out[-1] = out[-1].model_copy(update={"submit_request": re.sub(r"/{2,}", "/", submit_request)})
    return [s.model_dump() for s in out]


def record_confirmed(session: Session, owner_id: uuid.UUID, recipe_id: uuid.UUID, *, quiet: Sequence[bool] = (),
                     submit_request: str | None = None, known: Iterable[str | None] = ()) -> FormRecipe:
    """Esito `confermata`: dopo `TRUSTED_AFTER` una ricetta nuova diventa fidata e parte senza conferma.

    `quiet`: per ogni passo, se la corsa ha dato tutti i segnali «questo Avanti non registra nulla»
    (`network.quiet_steps`); vuoto = nessun segnale verificato. `submit_request`: il modello della richiesta d'invio
    vista al clic finale (`network.RequestLog.submit_pattern`). Una ricetta da reimparare resta prudente."""
    row = _get(session, owner_id, recipe_id)
    ok_runs = row.ok_runs + 1
    row.ok_runs, row.last_ok_at, row.updated_at = ok_runs, _now(), _now()
    if row.status != "da_reimparare":
        row.steps = _quiet(steps_of(row), quiet, submit_request, known)
    if row.status == "nuova" and ok_runs >= TRUSTED_AFTER:
        row.status = "fidata"
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def record_uncertain(session: Session, owner_id: uuid.UUID, recipe_id: uuid.UUID) -> FormRecipe:
    """Invio senza esito `confermata`: le corse «tranquille» non sono più consecutive, ogni «Avanti» torna prudente
    (§4.3, un segnale mancato). Stato e conteggio delle corse riuscite restano: la ricetta ha funzionato."""
    row = _get(session, owner_id, recipe_id)
    row.steps, row.updated_at = _prudent(steps_of(row)), _now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def mark_relearn(session: Session, owner_id: uuid.UUID, recipe_id: uuid.UUID) -> FormRecipe:
    """Un fallimento: `da_reimparare`, conteggio da capo e ogni «Avanti» di nuovo prudente (§4.3)."""
    row = _get(session, owner_id, recipe_id)
    row.steps = _prudent(steps_of(row))
    row.status, row.ok_runs, row.updated_at = "da_reimparare", 0, _now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
