"""Riesecuzione di un modulo da una ricetta salvata (spec 2026-12-07 §4.4, §5).

Passo per passo: impronta dello snapshot **prima** di compilare (uguale a quella del passo atteso, altrimenti ci si
ferma: la riparazione e il mappatore sono della tappa I5), campi ritrovati con i localizzatori in ordine dentro gli
iframe salvati e, in ultimo, con la voce `FieldRule.key` nello snapshot; poi «Avanti» o, all'ultimo passo,
`before_submit(filled)` e un solo clic su «Invia». Mai un secondo clic, mai una ripetizione: chi chiama decide che
fare di un passo fallito (`forms/run.py`: reimparare solo se nessun «Avanti» con `commits_on_advance` è stato
superato, altrimenti esito incerto). Lo stato finale lo dà solo `outcome.verdict`.

`values`: nome canonico → `Resolved`, con la provenienza (diventa `Filled.source` e `Filled.ref`); `files`: nome
canonico (`cv`, `lettera`) → percorso del file. `on_advance(indice, commits_on_advance)` parte subito **prima** del
clic su ogni «Avanti» (chi chiama vi scrive `percorso_avviato`: un crash dopo il clic lo trova già scritto);
`after_click()` dopo ogni clic (i redirect della pagina, come in `fill_form`). `on_step(indice, snapshot)` riceve la
struttura di ogni passo **prima** di compilarlo: serve a ripararlo o reimpararlo (`forms/relearn.py`)."""

import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from typing import Any, NamedTuple, Protocol, runtime_checkable

from searchjob.applications.forms import consent
from searchjob.applications.forms import recipe as recipes
from searchjob.applications.forms.agent import _blocker
from searchjob.applications.forms.drift import Element, elements, entry, fingerprint
from searchjob.applications.forms.fields import (
    KINDS,
    FormField,
    classify,
    consent_choice,
)
from searchjob.applications.forms.locators import find
from searchjob.applications.forms.outcome import (
    REQUEST_WINDOW_S,
    Evidence,
    RequestWatch,
    body_text,
    wait_signals,
)
from searchjob.applications.forms.snapshot import Snapshot, read_fields
from searchjob.applications.forms.widgets import (
    CHOICES,
    OTHER_OPTION,
    fill_widget,
    same_choice,
    widget_kind,
)
from searchjob.applications.gate import BeforeSubmit, Filled
from searchjob.applications.stops import StopCode
from searchjob.core.errors import friendly
from searchjob.profiles import RESERVED, Missing, Resolved

# `answer(question, kind)`: la risposta a una domanda del modulo, anche scoperta compilando; di solito
# `forms.run._answerer` (`profiles.resolve`, poi la lettera per la motivazione). `Missing` ferma il passo.
AnswerFn = Callable[[str, str], Resolved | Missing]
OnAdvance = Callable[[int, bool], None]

MAX_STEPS = 15  # come `fill_form`: un modulo infinito si ferma
DEADLINE_S = 300.0
TEXT_KINDS = frozenset({"text", "textarea", "email", "tel", "number", "url"})
WIDGET_KINDS = frozenset({"select", "combobox", "date", "file", "checkbox"})  # `forms/widgets.py` (tappa I6)
NEVER = frozenset({"sensibile", "identita", "ral_attuale"})  # sempre al capo, mai compilati da soli (§4.5)
# domande a cui il capo risponde nella banca risposte: senza risposta vanno in coda (come `forms.run._builder`)
BANK = frozenset({"disponibilita", "ral", "patente", "aperta", "lettera", "sconosciuta"})

NO_RECIPE = "Compilazione automatica del modulo non ancora disponibile: completalo tu"
DRIFT = "Il modulo è cambiato al passo {n}: SearchJob deve reimpararlo, completalo tu"
SLOW = "Il modulo richiede troppo tempo: completalo tu"
TOO_MANY = "Il modulo ha troppi passaggi: completalo tu"
NOT_FOUND = "Campo «{name}» non trovato nel modulo: completalo tu"
MISSING = "Manca la risposta per «{name}»: rispondi tu e la candidatura riparte"
SENSITIVE = "Il modulo chiede «{name}»: questi dati li inserisci tu"
MANUAL = "Campo «{name}» da compilare a mano"
REFUSED = "Il sito non accetta il valore del campo «{name}»: completalo tu"
NO_ADVANCE = "Pulsante «Avanti» non trovato al passo {n}: completalo tu"
NO_SUBMIT = "Pulsante di invio non trovato o non univoco: completa tu la candidatura"
NO_END = "Il sito non è passato al passo dopo il {n}: controlla la pagina"
CLICK_UNSURE = "Il clic su «Invia» non è andato a buon fine: verifica sul sito se la candidatura è arrivata"


@runtime_checkable
class RecipeLike(Protocol):
    """Quanto serve a `replay` della ricetta di I4a (`FormRecipe`): chiave, versione, passi."""

    @property
    def ats(self) -> str: ...

    @property
    def tenant(self) -> str: ...

    @property
    def version(self) -> int: ...

    @property
    def steps(self) -> Sequence[Any]: ...


@dataclass
class ReplayResult:
    submitted: bool  # clic su «Invia» avvenuto; lo stato finale lo dà solo `outcome.verdict`
    step: int  # ultimo passo raggiunto, da 1; 0 = pagina mai toccata
    reason: str | None  # perché si è fermato, per il capo
    code: StopCode | None  # codice della fermata per «Andamento»; None = non si è fermato
    evidence: Evidence | None
    screenshots: list[bytes] = field(default_factory=list)
    filled: list[Filled] = field(default_factory=list)
    unanswered: str | None = None  # domanda senza risposta: chi chiama la mette in coda nella banca risposte (§4.5)


def _ms(until: float) -> float:
    return max(1.0, min(30_000.0, (until - time.monotonic()) * 1000))


def _locate(page: Any, rule: recipes.FieldRule, refs: Mapping[str, str]) -> Any | None:
    """Il campo, solo se ritrovato con certezza (un elemento solo): localizzatori in ordine, poi la voce
    dell'impronta (`key`) nello snapshot appena letto. Niente XPath."""
    scope = page
    for frame in rule.frame:
        scope = scope.frame_locator(frame)
    for loc in rule.locators:
        target = find(scope, loc)
        if target.count() == 1:
            return target
    if not rule.frame and rule.key and (ref := refs.get(rule.key)):
        return page.get_by_ref(ref)
    return None


def _kind(rule: recipes.FieldRule) -> str:
    """Il tipo canonico di `classify`: `canonical` è un nome di `KINDS` o già il testo della domanda. Un nome del
    campo riservato («Stato civile e disponibilità») vince anche su un `canonical` noto: si ferma come dato sensibile."""
    if rule.name and (named := classify(FormField(ref="", role=rule.role, label=rule.name))) in RESERVED:
        return named
    c = rule.canonical
    return c if c in KINDS else classify(FormField(ref="", role=rule.role, label=c, kind=rule.kind))


def _ask(rule: recipes.FieldRule, answer: AnswerFn) -> Resolved | Missing:
    """`resolve` vuole la domanda (il nome del campo, o `canonical` se è già il testo) e il tipo canonico di
    `classify`, mai il tipo del widget («text», «select»)."""
    c = rule.canonical
    return answer((rule.name or c) if c in KINDS else c, _kind(rule))


def _value(rule: recipes.FieldRule, values: Mapping[str, Resolved], files: Mapping[str, str],
           answer: AnswerFn) -> tuple[str, Filled] | Missing:
    c = rule.canonical
    if c in files:
        return files[c], Filled(canonical=c, text=c, source="lettera" if c == "lettera" else "profilo", ref=c,
                                file=True)
    if _kind(rule) == "privacy_consenso":  # la regola fissa della prima corsa (`plan_fill`), mai una domanda
        yes = consent_choice(rule.kind, rule.options) if rule.required else None
        if yes is None:
            return Missing(question=rule.name or c)
        return yes, Filled(canonical="privacy_consenso", text=yes, source="profilo", ref="consenso",
                           label=rule.name or c)
    found = values.get(c) or _ask(rule, answer)
    if isinstance(found, Missing):
        return found
    if not found.text:
        return Missing(question=rule.name or c)
    return found.text, Filled(canonical=c, text=found.text, source=found.source, ref=found.ref)


class _Stop(NamedTuple):
    reason: str
    code: StopCode
    unanswered: str | None = None  # la domanda da mettere in coda nella banca risposte


def _to_queue(rule: recipes.FieldRule, missing: Missing) -> str | None:
    """La domanda senza risposta che il capo può dare nella banca risposte, come in `forms.run._builder`: mai un
    campo del profilo (si completa il profilo) né un dato riservato (resta al capo, mai salvato nella banca)."""
    question = missing.question
    reserved = classify(FormField(ref="", role=rule.role, label=question)) in RESERVED
    return question if _kind(rule) in BANK and not reserved else None


def _beyond(rule: recipes.FieldRule, live: FormField | None) -> bool:
    """Consenso oltre la candidatura (`forms/consent.py`): dal nome e dalle opzioni salvati e dal campo sulla pagina
    di adesso (etichetta, opzioni, testo vicino), mai da `canonical`, che il mappatore può aver scritto
    «privacy_consenso». Vale anche per le ricette salvate prima della tappa «Consensi»."""
    question = "" if rule.canonical in KINDS else rule.canonical
    if consent.beyond_application(rule.kind, f"{rule.name}\n{question}", rule.options):
        return True
    return live is not None and consent.beyond_application(live.kind, live.label, live.options, live.near)


def _fill_step(page: Any, step: recipes.RecipeStep, refs: Mapping[str, str], values: Mapping[str, Resolved],
               files: Mapping[str, str], answer: AnswerFn, filled: list[Filled], until: float,
               live: Mapping[str, FormField] | None = None) -> _Stop | None:
    """Compila i campi del passo; il motivo e il codice se ci si ferma (prima di scrivere il campo che manca) e, per
    una domanda senza risposta, la domanda da mettere in coda per il capo. `live`: ref → campo dello snapshot di
    adesso, per il testo vicino e lo stato spuntato."""
    for rule in step.fields:
        name = rule.name or rule.canonical
        if (kind := _kind(rule)) in NEVER:
            return _Stop(SENSITIVE.format(name=name), "documento_identita" if kind == "identita" else "altro")
        now = (live or {}).get(refs.get(rule.key, "")) if rule.key else None
        if _beyond(rule, now):  # mai spuntato da solo, mai chiesto alla banca: obbligatorio o già spuntato → il capo
            if rule.required or (now is not None and now.checked):
                return _Stop(consent.stop_reason(name, preset=now is not None and now.checked), "altro")
            continue
        got = _value(rule, values, files, answer)
        if isinstance(got, Missing):
            if rule.required:
                return _Stop(MISSING.format(name=name), "domanda_senza_risposta", _to_queue(rule, got))
            continue
        text, item = got
        target = _locate(page, rule, refs)
        if target is None:
            return _Stop(NOT_FOUND.format(name=name), "altro")
        if rule.kind in TEXT_KINDS:
            if target.input_value(timeout=_ms(until)) != text:  # già giusto (precompilato): non si riscrive
                target.fill(text, timeout=_ms(until))
            if target.input_value(timeout=_ms(until)) != text:  # rilettura
                return _Stop(REFUSED.format(name=name), "altro")
        elif rule.kind in WIDGET_KINDS:  # lo snapshot chiama «select» anche il menu a tendina scritto
            done = fill_widget(target, widget := widget_kind(target, rule.kind), text, options=rule.options)
            if not done.ok:
                return _Stop(f"Campo «{name}»: {done.reason}" if done.reason else MANUAL.format(name=name), "altro")
            if widget in CHOICES:  # il cancello controlla l'opzione sulla pagina, mai una diversa dal piano
                if not same_choice(text, shown := done.readback or ""):
                    return _Stop(f"Campo «{name}»: {OTHER_OPTION}", "altro")
                item = replace(item, text=shown)
        else:
            return _Stop(MANUAL.format(name=name), "altro")
        filled.append(item)
    return None


def _shows(page: Any, signal: str, until: float) -> bool:
    try:
        page.get_by_text(signal).first.wait_for(state="visible", timeout=_ms(until))
    except Exception:  # noqa: BLE001 - segnale mancato: il passo è fallito
        return False
    return True


def replay(page: Any, recipe: RecipeLike, values: Mapping[str, Resolved], files: Mapping[str, str], *,
           before_submit: BeforeSubmit, answer: AnswerFn, on_advance: OnAdvance | None = None,
           after_click: Callable[[], None] | None = None, deadline_s: float = DEADLINE_S,
           before_advance: BeforeSubmit | None = None,
           on_step: Callable[[int, Snapshot], None] | None = None) -> ReplayResult:
    """`before_advance(filled)`: il cancello sui campi scritti fin lì, prima di un «Avanti» con
    `commits_on_advance=True` (può già registrare la candidatura); un `Block` ferma senza clic."""
    steps = recipes.steps_of(recipe)
    if not steps:  # nessuna ricetta: la pagina non si tocca
        return ReplayResult(submitted=False, step=0, evidence=None, code="altro", reason=NO_RECIPE)
    known = [r.text for r in values.values()]
    settle = after_click or (lambda: None)
    until = time.monotonic() + deadline_s
    shots: list[bytes] = []
    filled: list[Filled] = []

    def end(number: int, reason: str | None, code: StopCode | None, *, submitted: bool = False,
            evidence: Evidence | None = None, unanswered: str | None = None) -> ReplayResult:
        with suppress(Exception):
            shots.append(page.screenshot(full_page=True))
        return ReplayResult(submitted, number, reason, code, evidence, shots, filled, unanswered)

    if len(steps) > MAX_STEPS:
        return end(0, TOO_MANY, "altro")
    last = len(steps) - 1
    for index, expected in enumerate(steps):
        number = index + 1
        try:
            if time.monotonic() > until:
                return end(number, SLOW, "altro")
            if reason := _blocker(page):
                return end(number, reason, "captcha" if "CAPTCHA" in reason else "accesso")
            snap = read_fields(page)
            if on_step is not None:
                on_step(index, snap)
            fp_strict, _ = fingerprint(elements(snap), known)
            step = recipes.step_for(recipe, fp_strict, index)
            if step is None or step.fp_strict != fp_strict or step != expected:  # deriva o pagina ferma
                return end(number, DRIFT.format(n=number), "altro")
            refs = {entry(Element(f.role, f.label, f.kind, f.required), known): f.ref for f in snap.fields}
            live = {f.ref: f for f in snap.fields}
            # un consenso oltre la candidatura già spuntato dal sito, anche fuori ricetta (la ricetta salta i facoltativi
            # e la sua impronta non dice «spuntato»): non parte mai così, decide il capo
            if preset := next((f for f in snap.fields if f.checked
                               and consent.beyond_application(f.kind, f.label, f.options, f.near)), None):
                return end(number, consent.stop_reason(preset.label, preset=True), "altro")
            if stopped := _fill_step(page, step, refs, values, files, answer, filled, until, live):
                return end(number, stopped.reason, stopped.code, unanswered=stopped.unanswered)
            shots.append(page.screenshot(full_page=True))
            button = find(page, step.advance)
            if button.count() != 1:
                return end(number, NO_SUBMIT if index == last else NO_ADVANCE.format(n=number), "altro")
        except Exception as exc:  # noqa: BLE001 - nessun clic fatto in questo passo: il motivo va al capo
            return end(number, f"Il modulo non si compila al passo {number}: {friendly(exc)}", "altro")
        if index == last:
            return _submit(page, button, before_submit, filled, settle, until, end, number)
        if step.commits_on_advance and before_advance is not None and (
                block := before_advance(list(filled))) is not None:
            return end(number, block.reason, block.code)  # nessun «Avanti»: niente può essere registrato
        if on_advance is not None:
            on_advance(index, step.commits_on_advance)  # prima del clic: un crash dopo lo trova già scritto
        try:
            button.click(timeout=_ms(until))
            page.wait_for_load_state()
            settle()
        except Exception as exc:  # noqa: BLE001
            return end(number, f"Il modulo non è andato avanti al passo {number}: {friendly(exc)}", "altro")
        if step.end_signal and not _shows(page, step.end_signal, until):
            return end(number, NO_END.format(n=number), "altro")
    return end(len(steps), TOO_MANY, "altro")  # non si arriva qui: l'ultimo passo invia o si ferma


def _submit(page: Any, button: Any, before_submit: BeforeSubmit, filled: list[Filled], settle: Callable[[], None],
            until: float, end: Callable[..., ReplayResult], number: int) -> ReplayResult:
    """Un solo clic su «Invia», dopo il sì di `before_submit`; poi solo i segnali della pagina, mai un altro clic."""
    if (block := before_submit(list(filled))) is not None:
        return end(number, block.reason, block.code)
    before_url, before_text = page.url, body_text(page)  # senza il testo di prima vale solo l'indirizzo
    with RequestWatch(page, before_url) as watch:
        try:
            button.click(timeout=_ms(until))
        except Exception:  # noqa: BLE001 - il clic può essere partito: esito incerto, nessun secondo clic
            return end(number, CLICK_UNSURE, "esito_incerto")
        evidence = Evidence(page=False, request=False, email=None)
        with suppress(Exception):
            page.wait_for_load_state()
            settle()
            page.wait_for_timeout(500)
            if reason := _blocker(page, login=False):  # sfida aperta dal clic (§6.2): il clic resta fatto
                return end(number, reason, "captcha", submitted=True,
                           evidence=Evidence(page=False, request=watch.signal, email=None))
            evidence = wait_signals(page, watch, before_text, before_url,
                                    window_s=max(0.0, min(REQUEST_WINDOW_S, until - time.monotonic())))
    return end(number, None, None, submitted=True, evidence=evidence)
