"""Agente form: osserva (snapshot AI) → compila con il piano deterministico → verifica.
Si ferma con «Serve intervento» davanti a CAPTCHA, login, dati sensibili, campi sconosciuti o troppi passaggi."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from searchjob.applications.forms.fields import (
    FillPlan,
    FormField,
    checkbox_state,
    classify,
)
from searchjob.applications.forms.snapshot import NEXT, Snapshot, read_fields
from searchjob.applications.gate import BeforeSubmit, Filled
from searchjob.applications.stops import StopCode

CONFIRMED = re.compile(r"grazie|candidatura (è stata )?(inviata|ricevuta)|application (was )?(submitted|received)|"
                       r"thank you", re.I)
CAPTCHA = re.compile(r"non sono un robot|i.?m not a robot|captcha", re.I)


@dataclass
class FormResult:
    status: Literal["inviata", "pronta", "serve_intervento"]
    reason: str | None = None
    screenshots: list[bytes] = field(default_factory=list)
    filled: dict[str, str] = field(default_factory=dict)  # etichetta → valore scritto
    code: StopCode | None = None  # codice della fermata quando la ferma `before_submit` (per «Andamento»)


def _blocker(page: Any) -> str | None:
    if page.locator("iframe[src*='recaptcha'], iframe[src*='hcaptcha'], iframe[title*='captcha' i]").count():
        return "Il modulo ha un CAPTCHA: completalo tu"
    if CAPTCHA.search(page.locator("body").inner_text(timeout=5000) or ""):
        return "Il modulo ha un CAPTCHA: completalo tu"
    if page.locator("input[type='password']").count():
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


def _fill(page: Any, snap: Snapshot, plan: FillPlan, files: dict[str, str], filled: dict[str, str], *,
          until: float = float("inf"), items: dict[str, Filled] | None = None) -> bool:
    """Compila i campi; restituisce False se il tempo del modulo finisce a metà (ogni azione aspetta al massimo
    il tempo rimasto, mai 30 secondi per campo oltre il limite). `items`: etichetta → campo scritto, con la
    provenienza, per `before_submit`."""
    items = {} if items is None else items
    by_ref: dict[str, FormField] = {f.ref: f for f in snap.fields}

    def left() -> float | None:
        remaining = until - time.monotonic()
        return None if remaining <= 0 else min(30_000.0, remaining * 1000)

    for ref, value in plan.values.items():
        if (ms := left()) is None:
            return False
        f, el = by_ref[ref], page.get_by_ref(ref)
        if f.kind == "radio":
            page.get_by_ref(snap.option_refs[ref][value]).check(timeout=ms)
        elif f.kind == "checkbox":
            if (state := checkbox_state(value)) is None:
                continue  # risposta non chiara: la casella resta all'utente
            el.check(timeout=ms) if state else el.uncheck(timeout=ms)
        elif f.kind == "select":
            el.select_option(label=value, timeout=ms)
        elif not (f.prefilled and el.input_value(timeout=ms) == value):  # già giusto: non si riscrive a ogni giro
            el.fill(value, timeout=ms)
        filled[f.label] = value
        items[f.label] = _item(f, plan, value)
    for ref, kind in plan.files.items():
        if kind in files:
            if (ms := left()) is None:
                return False
            page.get_by_ref(ref).set_input_files(files[kind], timeout=ms)
            filled[by_ref[ref].label] = kind
            items[by_ref[ref].label] = Filled(canonical=kind, text=kind, source="lettera" if kind == "lettera"
                                              else "profilo", ref=kind, file=True, label=by_ref[ref].label)
    return True


def fill_form(page: Any, plan_builder: Callable[[list[FormField]], FillPlan], *, files: dict[str, str],
              submit: bool, max_actions: int = 15, deadline_s: float = 300,
              before_submit: BeforeSubmit | None = None,
              after_click: Callable[[], None] | None = None,
              before_advance: BeforeSubmit | None = None,
              on_step: Callable[[Snapshot], None] | None = None) -> FormResult:
    """`max_actions` conta i clic su «Avanti»/«Invia» (un wizard infinito si ferma), non i singoli campi.
    `after_click()` parte dopo ogni clic: chi apre il modulo segue lì i redirect della pagina (`run.open_and_fill`).
    `before_submit(filled)`: subito prima del clic su «Invia», con tutti i campi scritti e la loro provenienza;
    un `Block` ferma senza cliccare (spec dell'invio §6.1). `before_advance(filled)`: lo stesso prima di ogni
    «Avanti», che senza ricetta può già registrare la candidatura (§4.3). `on_step(snapshot)` riceve la struttura di
    ogni passo **prima** di compilarlo, una volta per clic: da una corsa riuscita nasce la prima ricetta (I5b)."""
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
            return stop("Il modulo richiede troppo tempo: completalo tu")
        if reason := _blocker(page):
            return stop(reason)
        snap = read_fields(page)
        if on_step is not None:
            on_step(snap)
        plan = plan_builder(snap.fields)
        if reason := _stop_reason(plan, snap, files):
            return stop(reason)
        if not _fill(page, snap, plan, files, filled, until=start + deadline_s, items=items):
            return stop("Il modulo richiede troppo tempo: completalo tu")
        shots.append(page.screenshot(full_page=True))
        next_ref = next((ref for name, ref in snap.buttons.items() if NEXT.search(name)), None)
        submit_ref = snap.submit_ref()
        if next_ref:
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
        before = set((page.locator("body").inner_text(timeout=5000) or "").splitlines())
        page.get_by_ref(submit_ref).click()
        page.wait_for_load_state()
        settle()
        page.wait_for_timeout(500)
        shots.append(page.screenshot(full_page=True))
        after = (page.locator("body").inner_text(timeout=5000) or "").splitlines()
        if CONFIRMED.search("\n".join(line for line in after if line not in before)):  # solo testo nuovo
            return FormResult("inviata", None, shots, filled)
        return stop("Il sito non ha confermato l'invio: controlla la pagina")
    return stop("Il modulo ha troppi passaggi: completalo tu")
