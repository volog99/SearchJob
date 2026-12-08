"""Deriva di un modulo (spec invio automatico §4.8, §5): riparazione locale e, solo per i campi che né le regole né
le ricette conoscono, il mappatore. Si lavora sulla struttura di ogni passo presa **prima** di compilarlo (`capture`)
e a browser chiuso (mai browser e modello locale insieme). Chi chiama (`forms/run.py`) lo fa solo prima del clic
finale e mai dopo un «Avanti» che può aver registrato la candidatura."""

import logging
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from sqlmodel import Session

from searchjob import jobs
from searchjob.ai.runner import automatic, run_role
from searchjob.applications.forms import recipe as recipes
from searchjob.applications.forms.drift import (
    Element,
    compare,
    elements,
    entry,
    fingerprint,
    known_patterns,
    normalize_name,
)
from searchjob.applications.forms.fields import FormField, classify
from searchjob.applications.forms.locators import locators_for
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.forms.replay import NEVER
from searchjob.applications.forms.snapshot import NEXT, NOT_SUBMIT, Snapshot
from searchjob.privacy import Data

ROLE = "mappatore_campi"
SIMILAR = 0.7  # nomi «simili» nella riparazione: sotto, il campo è un altro
FROM_PROFILE = frozenset({"nome", "cognome", "nome_completo", "email", "telefono", "citta", "linkedin"})
FILES = frozenset({"cv", "lettera"})
STUCK = "Il modulo non va avanti: controlla sul sito i campi segnati in errore e completalo tu"
logger = logging.getLogger(__name__)


@dataclass
class Seen:
    """La struttura di un passo, senza valori."""

    items: list[Element]
    fields: list[tuple[FormField, list[recipes.Locator]]]
    buttons: list[str]
    submit: str | None  # il pulsante d'invio, solo se è uno e certo


@dataclass(frozen=True)
class Adapted:
    row: FormRecipe | None = None  # la versione nuova; None = niente di nuovo da provare
    note: str | None = None  # motivo per il capo, se diverso da quello della riesecuzione


def capture(page: Any, snap: Snapshot, known: Sequence[str]) -> Seen:
    fields = []
    for f in snap.fields:
        found: list[recipes.Locator] = []
        with suppress(Exception):  # un campo che non si lascia leggere resta senza localizzatori
            found = locators_for(page, f, known)
        fields.append((f, found))
    sure = snap.submit_ref()
    return Seen(elements(snap), fields, list(snap.buttons),
                next((name for name, ref in snap.buttons.items() if ref == sure), None))


def profile_values(profile: Any) -> list[str]:
    """Ogni dato personale della scheda che un sito potrebbe mostrare nelle etichette («Continua come…»)."""
    basics = (profile.sheet or {}).get("basics") or {}
    location = basics.get("location") or {}
    contacts = profile.contacts or {}
    name = basics.get("name") or profile.name or ""
    values = [name, *name.split(), contacts.get("email"), contacts.get("phone"),
              *(basics.get(k) for k in ("email", "phone", "url", "birthDate")),
              *(location.get(k) for k in ("address", "city", "postalCode")),
              *(p.get(k) for p in basics.get("profiles") or [] for k in ("url", "username"))]
    return [v for v in dict.fromkeys(values) if isinstance(v, str) and v.strip()]


def mapper_payload(fields: Sequence[FormField], known: Sequence[str]) -> dict[str, Any]:
    """Solo la struttura: etichette e opzioni senza dati del profilo, contatti e referenti. Se un'opzione contiene
    un dato del profilo non parte nessuna opzione."""
    patterns = known_patterns(known)

    def clean(text: str) -> str:
        for rx in patterns:
            text = rx.sub(" ", text)
        return " ".join(jobs.text_for_ai(text).split())

    return {"campi": [{"index": i, "role": f.role, "label": clean(f.label), "kind": f.kind, "required": f.required,
                       "options": [] if any(rx.search(o) for rx in patterns for o in f.options)
                       else [clean(o) for o in f.options]} for i, f in enumerate(fields)]}


def _map(session: Session, profile: Any, fields: Sequence[FormField]) -> dict[int, str]:
    with automatic():  # parte da «Da solo»: conta nel tetto automatico
        out = run_role(ROLE, mapper_payload(fields, profile_values(profile)), profile_id=profile.id, session=session,
                       data=Data.PERSONAL_TEXT)
    found: dict[int, str] = {}
    for item in out["fields"]:
        i, kind = item["index"], item["canonical"]
        if i < len(fields) and kind not in (None, "sconosciuta"):
            # un file solo per CV, lettera o documento (mai allegato); CV e lettera da allegare solo in un file
            fits = kind in FILES | {"identita"} if fields[i].kind == "file" else kind not in FILES
            if fits:
                found[i] = kind
    return found


def field_rule(f: FormField, key: str, found: list[recipes.Locator], kind: str | None, mapped_by: str) -> recipes.FieldRule:
    # profilo, file e campi vietati col nome canonico; tutto il resto è una domanda, risolta dal suo testo (§4.5)
    canonical = kind if kind in FROM_PROFILE | FILES | NEVER else f.label
    return recipes.FieldRule.model_validate({
        "key": key, "canonical": canonical, "role": f.role, "name": f.label, "kind": f.kind, "required": f.required,
        "options": f.options, "locators": found, "mapped_by": mapped_by})


def _kind_of(rule: recipes.FieldRule) -> str:
    if rule.canonical in FROM_PROFILE | FILES | NEVER:
        return rule.canonical
    return classify(FormField(ref="", role=rule.role, label=rule.name, required=rule.required, kind=rule.kind,
                              options=rule.options))


def _similar(f: FormField, gone: Sequence[recipes.FieldRule]) -> recipes.FieldRule | None:
    """Il campo di prima con un nome simile, solo se l'etichetta nuova dice la stessa cosa: un campo vietato o un
    altro canonico («Disponibilità» → «Disabilità», «Cognome» → «Nome») è un campo nuovo. Una domanda prende il
    testo nuovo: la risposta di quella vecchia («trasferte in Italia?») non vale per la nuova («all'estero?»)."""
    name = normalize_name(f.label)
    close = [r for r in gone if (r.role, r.kind) == (f.role, f.kind)
             and SequenceMatcher(None, name, normalize_name(r.name)).ratio() >= SIMILAR]
    if len(close) != 1:  # più candidati: non si indovina
        return None
    [prior], kind = close, classify(f)
    if kind not in ("sconosciuta", _kind_of(prior)):  # un vietato ha sempre un canonico suo
        return None
    if prior.canonical in FROM_PROFILE | FILES | NEVER:
        return prior
    return prior.model_copy(update={"canonical": f.label})


def _advance(old: recipes.RecipeStep, now: Seen, *, last: bool) -> recipes.Locator | None:
    """L'«Avanti» di prima se c'è ancora; altrimenti, all'ultimo passo, solo l'invio certo, e prima uno solo."""
    if old.advance.by != "role" or old.advance.name in now.buttons:
        return old.advance
    names = [now.submit] if last else [b for b in now.buttons if NEXT.search(b) and not NOT_SUBMIT.search(b)]
    if len(names) != 1 or not names[0]:
        return None
    return recipes.Locator(by="role", value="button", name=names[0])


def _same(a: recipes.RecipeStep, b: recipes.RecipeStep) -> bool:
    def view(s: recipes.RecipeStep) -> tuple[Any, ...]:
        return s.fp_strict, s.advance, [(f.key, f.canonical, f.locators) for f in s.fields]

    return view(a) == view(b)


def _step(session: Session, profile: Any, row: FormRecipe, old: recipes.RecipeStep, now: Seen,
          known: Sequence[str], *, last: bool) -> recipes.RecipeStep | None:
    fp_strict, fp_seq = fingerprint(now.items, known)
    verdict = compare(old.fp_seq, fp_seq).verdict
    base = recipes.current(session, row.owner_id, row.ats, row.tenant, base=True)
    by_key = {r.key: r for s in (recipes.steps_of(base) if base else []) for r in s.fields if r.key}
    by_key |= {r.key or entry(Element(r.role, r.name, r.kind, r.required), known): r for r in old.fields}
    keys = [entry(Element(f.role, f.label, f.kind, f.required), known) for f, _ in now.fields]
    gone = [r for r in old.fields if r.key not in keys]
    rules: dict[int, recipes.FieldRule] = {}
    unknown: list[int] = []
    for i, ((f, found), key) in enumerate(zip(now.fields, keys, strict=True)):
        prior = by_key.get(key) or (_similar(f, gone) if verdict == "riparare" else None)
        if prior is None and (kind := classify(f)) == "sconosciuta":
            if verdict == "reimparare":
                unknown.append(i)
            continue  # nella riparazione non c'è nessun obbligatorio nuovo: si lascia com'è
        if not found:
            if f.required:
                return None  # un obbligatorio che non si ritrova: la ricetta non serve
            continue
        if prior is not None:
            rules[i] = prior.model_copy(update={"key": key, "name": f.label, "required": f.required,
                                                "options": f.options, "locators": found})
        else:
            rules[i] = field_rule(f, key, found, kind, "banca" if kind == "aperta" else "regole")
    if unknown:
        mapped = _map(session, profile, [now.fields[i][0] for i in unknown])
        for position, i in enumerate(unknown):
            f, found = now.fields[i]
            if not found:
                if f.required:
                    return None
                continue
            linked = mapped.get(position)
            rules[i] = field_rule(f, keys[i], found, linked, "llm" if linked else "banca")
    advance = _advance(old, now, last=last)
    if advance is None:
        return None
    framed = [r for r in gone if r.frame]  # gli iframe non sono nello snapshot: le loro regole restano
    return old.model_copy(update={"fields": [*(rules[i] for i in sorted(rules)), *framed], "advance": advance,
                                  "fp_strict": fp_strict, "fp_seq": fp_seq})


def adapt(session: Session, profile: Any, row: FormRecipe, index: int, seen: Mapping[int, Seen],
          known: Sequence[str]) -> Adapted:
    """Ripara o reimpara il passo `index` e salva una versione nuova. `known`: gli stessi valori che `replay` toglie
    dall'impronta. Qualunque guasto (AI non disponibile, dato che non si può togliere) lascia la ricetta com'è."""
    steps = recipes.steps_of(row)
    now = seen.get(index)
    if now is None or not 0 <= index < len(steps):
        return Adapted()
    before = seen.get(index - 1)
    # pagina ferma: dopo «Avanti» la stessa firma dei campi di prima, non è il passo nuovo (`fill_multipage_form`)
    if before is not None and fingerprint(before.items, known)[0] == fingerprint(now.items, known)[0]:
        return Adapted(note=STUCK)
    try:
        step = _step(session, profile, row, steps[index], now, known, last=index == len(steps) - 1)
        if step is None or _same(step, steps[index]):
            return Adapted()
        steps[index] = step
        return Adapted(recipes.save_version(session, row.owner_id, row.ats, row.tenant, steps, known=known))
    except Exception:  # noqa: BLE001 - senza ricetta nuova il capo riceve il motivo della riesecuzione
        session.rollback()
        logger.exception("Modulo non reimparato")
        return Adapted()
