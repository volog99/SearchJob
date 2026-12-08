"""Agente form: osserva (snapshot AI) → compila con il piano deterministico → verifica.
Si ferma con «Serve intervento» davanti a CAPTCHA, login, dati sensibili, campi sconosciuti o troppi passaggi."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from searchjob.applications.forms import captcha
from searchjob.applications.forms.fields import (
    FillPlan,
    FormField,
    checkbox_state,
    classify,
)
from searchjob.applications.forms.outcome import (
    REQUEST_WINDOW_S,
    Evidence,
    RequestWatch,
    body_text,
    wait_signals,
)
from searchjob.applications.forms.snapshot import NEXT, Snapshot, read_fields
from searchjob.applications.forms.widgets import (
    CHOICES,
    OTHER_OPTION,
    fill_widget,
    same_choice,
    widget_kind,
)
from searchjob.applications.gate import BeforeSubmit, Filled
from searchjob.applications.stops import StopCode

CAPTCHA_REASON = "Il modulo ha un CAPTCHA: completalo tu"
SLOW = "Il modulo richiede troppo tempo: completalo tu"
ROBOT_CHECK_REASON = "Il sito fa un controllo anti-robot (CAPTCHA): completa tu la candidatura"
# anteprima ferma prima del primo «Avanti»: senza ricetta può già registrare la candidatura, e la conferma ricompila
# da capo (mai due invii, spec dell'invio §1)
MORE_STEPS = ("Prima pagina del modulo compilata: dopo «Avanti» il resto si compila alla conferma, con il controllo "
              "prima di ogni passo")


@dataclass
class FormResult:
    status: Literal["inviata", "pronta", "serve_intervento"]
    reason: str | None = None
    screenshots: list[bytes] = field(default_factory=list)
    filled: dict[str, str] = field(default_factory=dict)  # etichetta → valore scritto
    code: StopCode | None = None  # codice della fermata quando la ferma `before_submit` (per «Andamento»)
    clicked: bool = False  # clic su «Invia» fatto: mai un secondo tentativo automatico
    evidence: Evidence | None = None  # segnali dopo il clic, per `outcome.verdict`


def _blocker(page: Any, *, login: bool = True) -> str | None:
    """Solo rilevare (spec dell'invio §6.2): CAPTCHA e controlli anti-robot fermano il modulo, mai si risolvono.
    Dopo il clic su «Invia» `login=False`: la pagina di ringraziamento che propone di creare un account non è
    un accesso richiesto."""
    if kind := captcha.detect(page):
        return ROBOT_CHECK_REASON if kind == "cloudflare" else CAPTCHA_REASON
    if login and page.locator("input[type='password']").count():
        return "Il sito chiede l'accesso con un account: candidati tu"
    return None


def _stop_reason(plan: FillPlan, snap: Snapshot, files: dict[str, str]) -> str | None:
    if plan.sensitive:
        return "Il modulo chiede dati sensibili o documenti da gestire a mano: " + ", ".join(plan.sensitive)
    missing_files = [f.label for f in snap.fields if f.ref in plan.files and plan.files[f.ref] not in files
                     and f.required]
    if plan.human or missing_files:
        return "Campi da compilare a mano: " + ", ".join(plan.human + missing_files)
    if plan.open:
        return "Domande nuove senza risposta: " + ", ".join(f.label for f in plan.open)
    return None


def _item(f: FormField, plan: FillPlan, value: str) -> Filled:
    """Il campo scritto con la sua provenienza; senza provenienza nel piano vale come somiglianza senza prova."""
    canonical, source, ref = plan.origins.get(f.ref, (classify(f), "somiglianza", ""))
    return Filled(canonical=canonical, text=value, source=source, ref=ref, label=f.label)


def _put(target: Any, field_kind: str, value: str, label: str) -> tuple[str | None, str]:
    """Scrive con il widget giusto (`forms/widgets.py`) e rilegge: il motivo, con il nome del campo, se non tiene, e
    il valore sulla pagina. Per un widget a opzioni vale l'opzione riletta, e un'opzione diversa dal piano ferma il
    modulo: il cancello controlla ciò che parte, non ciò che si voleva scrivere."""
    kind = widget_kind(target, field_kind)
    done = fill_widget(target, kind, value)
    if not done.ok:
        return f"Campo «{label}»: {done.reason or 'da compilare a mano'}", value
    if kind not in CHOICES:
        return None, value
    shown = done.readback or ""
    return (None, shown) if same_choice(value, shown) else (f"Campo «{label}»: {OTHER_OPTION}", value)


def _fill(page: Any, snap: Snapshot, plan: FillPlan, files: dict[str, str], filled: dict[str, str], *,
          until: float = float("inf"), items: dict[str, Filled] | None = None) -> str | None:
    """Compila i campi con i widget, ognuno riletto dalla pagina; il motivo per fermarsi se il tempo del modulo
    finisce a metà (controllato prima di ogni campo; un widget aspetta al massimo pochi secondi per azione) o se un
    campo non tiene il valore (l'errore resta su quel campo). `items`: etichetta → campo scritto, con la
    provenienza, per `before_submit`."""
    items = {} if items is None else items
    by_ref: dict[str, FormField] = {f.ref: f for f in snap.fields}

    for ref, value in plan.values.items():
        if time.monotonic() >= until:
            return SLOW
        f, el = by_ref[ref], page.get_by_ref(ref)
        if f.kind == "radio":  # l'opzione del gruppo, spuntata e riletta come una casella
            reason, shown = _put(page.get_by_ref(snap.option_refs[ref][value]), "checkbox", "sì", f.label)[0], value
        elif f.kind == "checkbox" and checkbox_state(value) is None:
            continue  # risposta non chiara: la casella resta all'utente
        elif f.kind not in ("checkbox", "select") and f.prefilled and el.input_value(timeout=3000) == value:
            reason, shown = None, value  # già giusto: non si riscrive a ogni giro
        else:
            reason, shown = _put(el, f.kind, value, f.label)
        if reason is not None:
            return reason
        filled[f.label] = shown
        items[f.label] = _item(f, plan, shown)
    for ref, kind in plan.files.items():
        if kind in files:
            if time.monotonic() >= until:
                return SLOW
            if (reason := _put(page.get_by_ref(ref), "file", files[kind], by_ref[ref].label)[0]) is not None:
                return reason
            filled[by_ref[ref].label] = kind
            items[by_ref[ref].label] = Filled(canonical=kind, text=kind, source="lettera" if kind == "lettera"
                                              else "profilo", ref=kind, file=True, label=by_ref[ref].label)
    return None


def fill_form(page: Any, plan_builder: Callable[[list[FormField]], FillPlan], *, files: dict[str, str],
              submit: bool, max_actions: int = 15, deadline_s: float = 300,
              before_submit: BeforeSubmit | None = None,
              after_click: Callable[[], None] | None = None,
              before_advance: BeforeSubmit | None = None,
              outcome_wait_s: float = REQUEST_WINDOW_S,
              on_step: Callable[[Snapshot], None] | None = None) -> FormResult:
    """`max_actions` conta i clic su «Avanti»/«Invia» (un wizard infinito si ferma), non i singoli campi.
    `after_click()` parte dopo ogni clic: chi apre il modulo segue lì i redirect della pagina (`run.open_and_fill`).
    `before_submit(filled)`: subito prima del clic su «Invia», con tutti i campi scritti e la loro provenienza;
    un `Block` ferma senza cliccare (spec dell'invio §6.1). `before_advance(filled)`: lo stesso prima di ogni
    «Avanti», che senza ricetta può già registrare la candidatura (§4.3). `outcome_wait_s`: attesa massima dei
    segnali dopo il clic su «Invia» (`outcome.wait_signals`). `on_step(snapshot)` riceve la struttura di ogni passo
    **prima** di compilarlo, una volta per clic: da una corsa riuscita nasce la prima ricetta (I5b)."""
    if submit and before_submit is None:  # mai un clic su «Invia» senza il cancello (revisione #253)
        raise ValueError("Invio del modulo senza controllo prima del clic")
    settle = after_click or (lambda: None)
    start, shots, filled = time.monotonic(), [], {}
    items: dict[str, Filled] = {}

    def stop(reason: str) -> FormResult:
        shots.append(page.screenshot(full_page=True))
        return FormResult("serve_intervento", reason, shots, filled)

    for _ in range(max_actions):
        if time.monotonic() - start > deadline_s:
            return stop(SLOW)
        if reason := _blocker(page):
            return stop(reason)
        snap = read_fields(page)
        if on_step is not None:
            on_step(snap)
        plan = plan_builder(snap.fields)
        if plan.consents:  # consenso oltre la candidatura (`forms/consent.py`): mai dato da solo, decide il capo
            result = stop("; ".join(plan.consents[:2]) + (f"; e altri {len(plan.consents) - 2}"
                                                         if len(plan.consents) > 2 else ""))
            result.code = "altro"
            return result
        if reason := _stop_reason(plan, snap, files):
            return stop(reason)
        if reason := _fill(page, snap, plan, files, filled, until=start + deadline_s, items=items):
            return stop(reason)
        shots.append(page.screenshot(full_page=True))
        next_ref = next((ref for name, ref in snap.buttons.items() if NEXT.search(name)), None)
        submit_ref = snap.submit_ref()
        if next_ref:
            if not submit:  # anteprima: nessun «Avanti», che la conferma ripeterebbe (mai due invii, §1)
                return FormResult("pronta", MORE_STEPS, shots, filled)
            if before_advance and (block := before_advance(list(items.values()))) is not None:
                result = stop(block.reason)  # il cancello dice di no: nessun «Avanti»
                result.code = block.code
                return result
            page.get_by_ref(next_ref).click()
            page.wait_for_timeout(300)
            settle()
            continue
        if not submit_ref:
            return stop("Pulsante di invio non trovato o non univoco: completa tu la candidatura")
        if not submit:
            return FormResult("pronta", None, shots, filled)
        if before_submit and (block := before_submit(list(items.values()))) is not None:
            result = stop(block.reason)  # il cancello dice di no: nessun clic
            result.code = block.code
            return result
        return _submit(page, submit_ref, settle, stop, shots, filled,
                       window_s=max(0.0, min(outcome_wait_s, start + deadline_s - time.monotonic())))
    return stop("Il modulo ha troppi passaggi: completalo tu")


def _submit(page: Any, submit_ref: str, settle: Callable[[], None], stop: Callable[[str], FormResult],
            shots: list[bytes], filled: dict[str, str], *, window_s: float) -> FormResult:
    """Un solo clic su «Invia», poi solo i segnali (spec dell'invio §4.6): «inviata» vuol dire «clic fatto», l'esito
    lo dà `outcome.verdict` su `evidence`. Una sfida comparsa dopo il clic ferma, ma il clic resta fatto."""
    before_text, before_url = body_text(page), page.url
    with RequestWatch(page, before_url) as watch:
        page.get_by_ref(submit_ref).click()
        page.wait_for_load_state()
        settle()
        page.wait_for_timeout(500)
        if reason := _blocker(page, login=False):  # sfida aperta dal clic: forse non partita, mai ripetuta
            result = stop(reason)
            result.clicked, result.code = True, "captcha"
            result.evidence = Evidence(page=False, request=watch.signal, email=None)
            return result
        evidence = wait_signals(page, watch, before_text, before_url, window_s=window_s)
    shots.append(page.screenshot(full_page=True))
    return FormResult("inviata", None, shots, filled, clicked=True, evidence=evidence)
