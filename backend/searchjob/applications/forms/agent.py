"""Agente form: osserva (snapshot AI) → compila con il piano deterministico → verifica.
Si ferma con «Serve intervento» davanti a CAPTCHA, login, dati sensibili, campi sconosciuti o troppi passaggi."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from searchjob.applications.forms import captcha
from searchjob.applications.forms.fields import FillPlan, FormField, checkbox_state
from searchjob.applications.forms.outcome import CONFIRMED
from searchjob.applications.forms.snapshot import NEXT, Snapshot, read_fields

CAPTCHA_REASON = "Il modulo ha un CAPTCHA: completalo tu"
ROBOT_CHECK_REASON = "Il sito fa un controllo anti-robot (CAPTCHA): completa tu la candidatura"


@dataclass
class FormResult:
    status: Literal["inviata", "pronta", "serve_intervento"]
    reason: str | None = None
    screenshots: list[bytes] = field(default_factory=list)
    filled: dict[str, str] = field(default_factory=dict)  # etichetta → valore scritto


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


def _fill(page: Any, snap: Snapshot, plan: FillPlan, files: dict[str, str], filled: dict[str, str], *,
          until: float = float("inf")) -> bool:
    """Compila i campi; restituisce False se il tempo del modulo finisce a metà (ogni azione aspetta al massimo
    il tempo rimasto, mai 30 secondi per campo oltre il limite)."""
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
        else:
            el.fill(value, timeout=ms)
        filled[f.label] = value
    for ref, kind in plan.files.items():
        if kind in files:
            if (ms := left()) is None:
                return False
            page.get_by_ref(ref).set_input_files(files[kind], timeout=ms)
            filled[by_ref[ref].label] = kind
    return True


def fill_form(page: Any, plan_builder: Callable[[list[FormField]], FillPlan], *, files: dict[str, str],
              submit: bool, max_actions: int = 15, deadline_s: float = 300,
              before_submit: Callable[[], None] | None = None,
              after_click: Callable[[], None] | None = None) -> FormResult:
    """`max_actions` conta i clic su «Avanti»/«Invia» (un wizard infinito si ferma), non i singoli campi.
    `after_click()` parte dopo ogni clic: chi apre il modulo segue lì i redirect della pagina (`run.open_and_fill`)."""
    settle = after_click or (lambda: None)
    start, shots, filled = time.monotonic(), [], {}

    def stop(reason: str) -> FormResult:
        shots.append(page.screenshot(full_page=True))
        return FormResult("serve_intervento", reason, shots, filled)

    for _ in range(max_actions):
        if time.monotonic() - start > deadline_s:
            return stop("Il modulo richiede troppo tempo: completalo tu")
        if reason := _blocker(page):
            return stop(reason)
        snap = read_fields(page)
        plan = plan_builder(snap.fields)
        if reason := _stop_reason(plan, snap, files):
            return stop(reason)
        if not _fill(page, snap, plan, files, filled, until=start + deadline_s):
            return stop("Il modulo richiede troppo tempo: completalo tu")
        shots.append(page.screenshot(full_page=True))
        next_ref = next((ref for name, ref in snap.buttons.items() if NEXT.search(name)), None)
        submit_ref = snap.submit_ref()
        if next_ref:
            page.get_by_ref(next_ref).click()
            page.wait_for_timeout(300)
            settle()
            continue
        if not submit_ref:
            return stop("Pulsante di invio non trovato o non univoco: completa tu la candidatura")
        if not submit:
            return FormResult("pronta", None, shots, filled)
        if before_submit:
            before_submit()  # traccia l'invio: dopo un crash non si ricompila (niente doppio invio)
        before = set((page.locator("body").inner_text(timeout=5000) or "").splitlines())
        page.get_by_ref(submit_ref).click()
        page.wait_for_load_state()
        settle()
        page.wait_for_timeout(500)
        if reason := _blocker(page, login=False):  # sfida comparsa solo dopo il clic: l'invio non è partito
            return stop(reason)
        shots.append(page.screenshot(full_page=True))
        after = (page.locator("body").inner_text(timeout=5000) or "").splitlines()
        if CONFIRMED.search("\n".join(line for line in after if line not in before)):  # solo testo nuovo
            return FormResult("inviata", None, shots, filled)
        return stop("Il sito non ha confermato l'invio: controlla la pagina")
    return stop("Il modulo ha troppi passaggi: completalo tu")
