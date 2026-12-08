"""Prima ricetta di un modulo (spec invio automatico §4.3, §5): dalla corsa riuscita di `fill_form` (clic su «Invia»
e conferma della pagina) nasce la ricetta dell'azienda, in stato `nuova` e prudente su ogni passo.

Entra solo la struttura che `relearn.capture` vede **prima** di compilare ogni passo: ruolo, nome, tipo, obbligatorio,
opzioni del sito e localizzatori, mai un valore. L'impronta usa gli stessi valori noti di `replay` (`known`), così la
corsa dopo la ritrova; gli altri dati del profilo e i testi scritti (`extra`) si tolgono anche loro, e se uno di loro
compare nella struttura la ricetta non si salva. Si salva solo se l'azienda non ha una ricetta o se la sua è da
reimparare: una ricetta in uso o in attesa della conferma del capo non si tocca."""

import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from sqlmodel import Session

from searchjob.applications.forms import recipe as recipes
from searchjob.applications.forms.drift import Element, entry, fingerprint, scrub_seq
from searchjob.applications.forms.fields import classify
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.forms.relearn import Seen, field_rule, profile_values
from searchjob.applications.forms.snapshot import NEXT

SHORT = 4  # testi scritti più corti («Sì», «No», «B») non identificano nessuno: toglierli guasterebbe le opzioni
CHOICES = frozenset({"file", "checkbox", "radio", "select"})  # scelte tra ciò che offre il sito, non testi scritti


# particelle dei nomi («Anna Di Marco»): non sono un dato e toglierle rovinerebbe etichette come «Data di inizio»
PARTICLES = frozenset({"di", "de", "da", "del", "della", "dei", "degli", "delle", "dal", "dalla", "lo", "la", "le",
                       "van", "von", "der", "den", "du", "dos", "das", "el", "al", "ben", "bin", "mac", "mc", "st"})
NAME_WORD = 4  # parole del nome più corte («Li», «Wu») restano solo dentro il valore intero


def refusal_values(profile: Any) -> list[str]:
    """I dati del profilo da togliere dalla ricetta e che, trovati nella struttura, la fanno rifiutare: i valori interi
    (nome completo, contatti, indirizzo…) e le parole del nome di almeno 4 lettere che non siano particelle."""
    name = ((profile.sheet or {}).get("basics") or {}).get("name") or profile.name or ""
    words = set(name.split())
    whole = [v for v in profile_values(profile) if v not in words or v == name.strip()]
    long = [w for w in dict.fromkeys(name.split()) if len(w) >= NAME_WORD and w.casefold() not in PARTICLES]
    return list(dict.fromkeys([*whole, *long]))


def _step(now: Seen, known: Sequence[str], filled: Mapping[str, str], *, last: bool) -> recipes.RecipeStep | None:
    rules = []
    for f, found in now.fields:
        kind = classify(f)
        if not f.required and f.label not in filled:
            continue  # facoltativo non scritto in questa corsa: non si sa se e come si compila
        if kind == "sconosciuta" or not found:  # `fill_form` non l'ha compilato: resta fuori, se è facoltativo
            if f.required:
                return None
            continue
        key = entry(Element(f.role, f.label, f.kind, f.required), known)
        rules.append(field_rule(f, key, found, kind, "banca" if kind == "aperta" else "regole"))
    # il pulsante che `fill_form` ha cliccato: il primo «Avanti» o, all'ultimo passo, l'invio certo
    name = now.submit if last else next((b for b in now.buttons if NEXT.search(b)), None)
    if not name:
        return None
    fp_strict, fp_seq = fingerprint(now.items, known)
    return recipes.RecipeStep(fields=rules, advance=recipes.Locator(by="role", value="button", name=name),
                              end_signal="", fp_strict=fp_strict, fp_seq=fp_seq)


def first_steps(seen: Sequence[Seen | None], known: Sequence[str], *,
                filled: Mapping[str, str]) -> list[recipes.RecipeStep] | None:
    """Un passo per clic di `fill_form`; None se la corsa non basta a rieseguire il modulo: un passo non letto, la
    pagina ferma (stessa impronta dopo «Avanti»), un obbligatorio che non si ritrova, un «Avanti» o un invio incerti.
    `filled`: etichetta → valore scritto nella corsa (`FormResult.filled`); i facoltativi non scritti restano fuori."""
    steps: list[recipes.RecipeStep] = []
    for i, now in enumerate(seen):
        step = _step(now, known, filled, last=i == len(seen) - 1) if now is not None else None
        if step is None or (steps and steps[-1].fp_strict == step.fp_strict):
            return None
        steps.append(step)
    return steps or None


def written_values(seen: Sequence[Seen | None], filled: Mapping[str, str]) -> list[str]:
    """I testi scritti nel modulo (risposte della banca comprese), da togliere dalla ricetta; non i file, le caselle e
    le scelte tra le opzioni del sito, che sono struttura."""
    fields = {f.label: f for s in seen if s is not None for f, _ in s.fields}
    out = []
    for label, value in filled.items():
        f = fields.get(label)
        if len(value.strip()) >= SHORT and (f is None or (f.kind not in CHOICES and not f.options)):
            out.append(value)
    return out


def save_first(session: Session, owner_id: uuid.UUID, ats: str, tenant: str, seen: Sequence[Seen | None],
               known: Sequence[str], extra: Sequence[str], *, filled: Mapping[str, str]) -> FormRecipe | None:
    """La ricetta `nuova` dalla corsa riuscita; None se non serve o non si può salvare senza un valore. `extra`: di
    solito `refusal_values(profilo)` più `written_values(seen, filled)`."""
    row = recipes.current(session, owner_id, ats, tenant)
    if row is not None and row.status != "da_reimparare":
        return None
    steps = first_steps(seen, known, filled=filled)
    every = [*known, *extra]
    if steps is None or any(scrub_seq(s.fp_seq, every) != s.fp_seq for s in steps):
        return None  # un valore nella struttura: l'impronta cambierebbe da una corsa all'altra
    try:
        return recipes.save_version(session, owner_id, ats, tenant, steps, known=every)
    except ValueError:  # un campo si ritrova solo con un dato del profilo: meglio nessuna ricetta
        return None
