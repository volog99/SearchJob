# Adattato da skyvern/core/script_generations/fuzzy_matcher.py (`match_option`), skyvern_page.py
# (`fill_autocomplete`, `upload_file`), extract_form_fields.js (`isStableId`, `buildOptionSelector`, `getGroupLabel`)
# e webeye/actions/handler.py (rilettura del valore, casella dietro l'etichetta), commit 7a33296a, AGPL-3.0;
# regole sui campi trappola e precompilati da ApplyPilot/apply/prompt.py «FORM TRICKS», commit 4a8d521f, AGPL-3.0.
"""Compilazione dei widget del modulo (spec 2026-12-07 §5 «Widget»): select, combobox, date, file, caselle, testo.

Ogni scrittura si rilegge dalla pagina; ciò che non si rilegge uguale passa al capo e nessuna opzione si indovina.
Un testo precompilato dall'ATS (dopo il CV) viene riscritto con il valore del profilo. Iframe (`frame_locator`) e
popup (`context.expect_page`) li gestisce chi chiama: qui `target` è il localizzatore del campo."""

import re
import time
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal

from searchjob.applications.forms.fields import checkbox_state

WidgetKind = Literal["select", "combobox", "date", "file", "checkbox", "text"]

_TIMEOUT_MS = 3000
_SETTLED_S = 0.4  # più del ritardo tipico (100-300 ms) con cui i menu a tendina rifiltrano
_HAND_OVER = "Campo da compilare a mano"
_REFUSED = "Il sito non ha tenuto il valore scritto: da compilare a mano"
_NO_OPTION = "Nessuna opzione corrisponde con certezza: scegli tu"


@dataclass(frozen=True)
class WidgetResult:
    ok: bool
    readback: str | None = None  # valore riletto dalla pagina dopo la scrittura
    reason: str | None = None  # perché passa al capo


@dataclass(frozen=True)
class GroupOption:
    label: str
    selector: str | None  # localizzatore Playwright di questa sola opzione; None se non ce n'è uno univoco


@dataclass(frozen=True)
class OptionGroup:
    question: str | None  # testo della domanda del gruppo di radio o caselle
    options: list[GroupOption]


# --- scelta dell'opzione ---

_NEGATIONS = {"no", "non", "not", "nessun", "nessuno", "nessuna", "senza", "mai", "never", "none"}


def _normalize(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.lower())
    plain = "".join(c for c in folded if not unicodedata.combining(c) and c not in "'’`")
    return " ".join(plain.split()).strip(" .:;*…")


def _contains(big: str, small: str) -> bool:
    """`small` compare in `big` a parole intere e senza cambiare il senso («disponibile» non è «non disponibile»)."""
    if not small or small.replace(" ", "").isdigit():  # «5» non è dentro «1,5 anni»
        return False
    if bool(_NEGATIONS & set(re.findall(r"\w+", big))) != bool(_NEGATIONS & set(re.findall(r"\w+", small))):
        return False
    return re.search(rf"(?<!\w){re.escape(small)}(?!\w)", big) is not None


def _stem(text: str) -> str:
    return " ".join(w.rstrip("s") or w for w in text.split())


def match_option(options: Sequence[str], value: str) -> str | None:
    """L'opzione che corrisponde a `value`, oppure None: un'opzione incerta non si sceglie mai.

    Uguale, poi a parole intere, poi senza il plurale; a ogni passo vale solo se la candidata è una."""
    wanted = _normalize(value)
    if not wanted:
        return None
    normalized = [(o, n) for o in options if (n := _normalize(o))]
    exact = [o for o, n in normalized if n == wanted]
    if exact:
        return exact[0]
    for fold in (str, _stem):
        w = fold(wanted)
        found = {o for o, n in normalized if _contains(fold(n), w) or _contains(w, fold(n))}
        if found:
            return found.pop() if len(found) == 1 else None
    return None


# --- campi trappola ---

_TRAP_TEXT = re.compile(r"leave (this )?(field )?(blank|empty)|do not fill|lascia(re)? (questo campo )?vuoto|"
                        r"non compilare|honeypot", re.IGNORECASE)

_FACTS_JS = r"""el => {
  const shown = e => { const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0
      && r.right + scrollX > 0 && r.bottom + scrollY > 0; };
  const labels = Array.from(el.labels || []);
  return {
    text: [el.name, el.id, el.getAttribute("aria-label"), el.placeholder, ...labels.map(l => l.textContent)].join(" "),
    shown: shown(el) && getComputedStyle(el).opacity !== "0",
    labelShown: labels.some(shown),
    type: (el.getAttribute("type") || "").toLowerCase(),
  };
}"""


def is_trap(target: Any) -> bool:
    """Campo che una persona non vede o che chiede di restare vuoto: si salta. I file nascosti sono normali."""
    facts = target.evaluate(_FACTS_JS)
    if _TRAP_TEXT.search(facts["text"]):
        return True
    if facts["type"] == "file" or facts["shown"]:
        return False
    if facts["type"] in ("checkbox", "radio"):
        return not facts["labelShown"]  # la casella disegnata dall'etichetta è nascosta ma vera
    # il campo di ricerca di un menu a tendina può essere trasparente finché non ha il fuoco
    return target.get_attribute("role") != "combobox" or not target.is_visible()


# --- widget ---

def _text(target: Any, value: str) -> WidgetResult:
    target.fill(value, timeout=_TIMEOUT_MS)
    target.blur()  # le maschere e le validazioni del sito agiscono all'uscita dal campo
    got = target.input_value(timeout=_TIMEOUT_MS)
    same = got.strip().replace("\r\n", "\n") == value.strip().replace("\r\n", "\n")
    if not same and target.get_attribute("type") == "tel":  # il sito riformatta il numero: contano le cifre
        same = re.sub(r"\D", "", got) == re.sub(r"\D", "", value) != ""
    return WidgetResult(ok=True, readback=got) if same else WidgetResult(ok=False, readback=got, reason=_REFUSED)


def _select(target: Any, value: str) -> WidgetResult:
    entries = target.evaluate("e => Array.from(e.options, (o, i) => [i, o.label, o.value, o.disabled])")
    usable = {label: index for index, label, raw, disabled in entries if raw != "" and not disabled}
    chosen = match_option(list(usable), value)
    if chosen is None:
        return WidgetResult(ok=False, reason=_NO_OPTION)
    target.select_option(index=usable[chosen], timeout=_TIMEOUT_MS)
    got = target.evaluate("e => e.selectedIndex < 0 ? '' : e.options[e.selectedIndex].label")
    return WidgetResult(ok=True, readback=got) if got == chosen else WidgetResult(ok=False, reason=_REFUSED)


# la scelta è nel campo, oppure in un elemento vicino che non è l'elenco né un'etichetta (React-Select)
_COMMITTED_JS = r"""(el, chosen) => {
  if ((el.value || "").trim() === chosen) return true;
  let box = el.parentElement;
  for (let i = 0; i < 3 && box && box !== document.body; i++, box = box.parentElement) {
    for (const node of box.querySelectorAll("*")) {
      if (node.closest("[role=listbox], [role=option], label, select")) continue;
      if (node.getClientRects().length && node.textContent.trim() === chosen) return true;
    }
  }
  return false;
}"""


def _combobox(target: Any, value: str) -> WidgetResult:
    handle = target.element_handle(timeout=_TIMEOUT_MS)
    frame = handle.owner_frame()  # le opzioni stanno nel frame del campo
    listed = target.get_attribute("aria-controls") or target.get_attribute("aria-owns")
    options = frame.locator(f'[id="{listed}"] [role="option"]:visible' if listed else '[role="option"]:visible')

    def pick() -> str | None:
        deadline = time.monotonic() + _TIMEOUT_MS / 2000
        seen, since = None, 0.0
        while True:  # le opzioni arrivano in ritardo: l'elenco vale solo quando smette di cambiare
            texts = [t.strip() for t in options.all_inner_texts()]
            if texts != seen:
                seen, since = texts, time.monotonic()
            chosen = match_option(texts, value) if time.monotonic() - since >= _SETTLED_S else None
            if chosen is not None or time.monotonic() > deadline:
                return chosen
            frame.wait_for_timeout(50)

    target.click(timeout=_TIMEOUT_MS)
    editable = target.is_editable()
    if editable:
        target.fill("", timeout=_TIMEOUT_MS)
        target.press_sequentially(value, timeout=_TIMEOUT_MS * 2)
    chosen = pick()
    if chosen is None and editable:  # ciò che si è scritto filtra via tutto: si guarda l'elenco intero
        target.fill("", timeout=_TIMEOUT_MS)
        chosen = pick()
    if chosen is None:
        if editable:
            target.fill("", timeout=_TIMEOUT_MS)
        target.press("Escape")
        return WidgetResult(ok=False, reason=_NO_OPTION)
    texts = [t.strip() for t in options.all_inner_texts()]
    options.nth(texts.index(chosen)).click(timeout=_TIMEOUT_MS)
    target.blur()
    if not target.evaluate(_COMMITTED_JS, chosen):
        return WidgetResult(ok=False, reason=_REFUSED)
    return WidgetResult(ok=True, readback=chosen)


_PLACEHOLDER_DATE = re.compile(r"^\W*(dd|gg|mm|yyyy|aaaa)([/.\-])(dd|gg|mm)\2(dd|gg|yyyy|aaaa)\W*$", re.IGNORECASE)
_PARTS = {"dd": "%d", "gg": "%d", "mm": "%m", "yyyy": "%Y", "aaaa": "%Y"}
_LANG_FORMATS = {"it": "%d/%m/%Y", "fr": "%d/%m/%Y", "es": "%d/%m/%Y", "pt": "%d/%m/%Y", "en-gb": "%d/%m/%Y",
                 "en": "%m/%d/%Y", "en-us": "%m/%d/%Y", "de": "%d.%m.%Y"}


def _parse_date(value: str) -> date | None:
    """Solo AAAA-MM-GG o GG/MM/AAAA (il formato del profilo): «da subito» non è una data."""
    iso = re.fullmatch(r"\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*", value)
    local = re.fullmatch(r"\s*(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\s*", value)
    parts = iso.groups() if iso else local.groups()[::-1] if local else None
    if parts is None:
        return None
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def _date_format(target: Any) -> str | None:
    found = _PLACEHOLDER_DATE.match(target.get_attribute("placeholder") or "")
    if found:
        first, sep, second, third = found.groups()
        parts = [_PARTS[p.lower()] for p in (first, second, third)]
        return sep.join(parts) if len(set(parts)) == 3 else None
    lang = (target.evaluate("e => e.ownerDocument.documentElement.lang") or "").lower()
    return _LANG_FORMATS.get(lang) or (_LANG_FORMATS.get(lang.split("-")[0]) if lang[:2] != "en" else None)


def _date(target: Any, value: str) -> WidgetResult:
    day = _parse_date(value)
    if day is None or not target.is_editable(timeout=_TIMEOUT_MS):
        return WidgetResult(ok=False, reason="Data da inserire a mano")
    fmt = "%Y-%m-%d" if target.get_attribute("type") == "date" else _date_format(target)
    if fmt is None:
        return WidgetResult(ok=False, reason="Il sito non dice in che formato vuole la data: inseriscila tu")
    return _text(target, day.strftime(fmt))


_FILE_FACTS_JS = r"""e => ({
  input: e.tagName === "INPUT" && e.type === "file",
  submits: (e.tagName === "BUTTON" && e.type === "submit" && !!e.form)
    || (e.tagName === "INPUT" && ["submit", "image"].includes(e.type)),
})"""


def _file(target: Any, value: str) -> WidgetResult:
    """Chi chiama decide quale file allegare (mai un documento d'identità senza conferma)."""
    path = Path(value)
    if not path.is_file():
        return WidgetResult(ok=False, reason="Il file da allegare non c'è più")
    facts = target.evaluate(_FILE_FACTS_JS)
    if facts["submits"]:  # mai un clic che invia il modulo
        return WidgetResult(ok=False, reason="Allegato da caricare a mano")
    frame = target.element_handle(timeout=_TIMEOUT_MS).owner_frame()
    if facts["input"]:
        target.set_input_files(str(path), timeout=_TIMEOUT_MS)
        if target.evaluate("e => e.files.length ? e.files[0].name : ''") == path.name:
            return WidgetResult(ok=True, readback=path.name)
    else:
        with target.page.expect_file_chooser(timeout=_TIMEOUT_MS) as chooser:
            target.click(timeout=_TIMEOUT_MS)
        chooser.value.set_files(str(path))
        if chooser.value.element.evaluate("e => e.files.length ? e.files[0].name : ''") == path.name:
            return WidgetResult(ok=True, readback=path.name)
    # il sito ha svuotato il campo dopo averlo letto: la prova è il nome mostrato nella pagina
    frame.get_by_text(path.name).first.wait_for(state="visible", timeout=_TIMEOUT_MS)
    return WidgetResult(ok=True, readback=path.name)


def _checkbox(target: Any, value: str) -> WidgetResult:
    wanted = checkbox_state(value)
    if wanted is None:
        return WidgetResult(ok=False, reason=_HAND_OVER)
    if target.is_checked(timeout=_TIMEOUT_MS) != wanted:
        if target.is_visible():
            target.click(timeout=_TIMEOUT_MS)
        else:  # casella disegnata dall'etichetta: si clicca quella
            target.evaluate("e => (e.labels && e.labels[0] || e).click()")
    if target.is_checked(timeout=_TIMEOUT_MS) != wanted:
        return WidgetResult(ok=False, reason=_REFUSED)
    return WidgetResult(ok=True, readback="sì" if wanted else "no")


_FILLERS = {"select": _select, "combobox": _combobox, "date": _date, "file": _file, "checkbox": _checkbox,
            "text": _text}


def fill_widget(target: Any, kind: WidgetKind, value: str, *, options: Sequence[str] = ()) -> WidgetResult:  # noqa: ARG001 - contratto C0: le opzioni vere si leggono dalla pagina
    """Scrive `value` nel campo e lo rilegge. Per un radio o una casella di un gruppo: `read_group`, `match_option`
    sulle etichette, poi `fill_widget` con «sì» sul localizzatore dell'opzione scelta."""
    if not value.strip():
        return WidgetResult(ok=False, reason=_HAND_OVER)
    from playwright.sync_api import Error as PlaywrightError

    try:
        if kind != "file" and is_trap(target):
            return WidgetResult(ok=False, reason="Campo nascosto che va lasciato vuoto")
        return _FILLERS[kind](target, value)
    except (PlaywrightError, OSError):  # campo sparito, bloccato o ambiguo: l'errore resta su questo campo
        return WidgetResult(ok=False, reason=_HAND_OVER)


# --- gruppi di radio e caselle ---

_GROUP_JS = r"""el => {
  const root = el.getRootNode();
  const aria = el.getAttribute("role");
  let els = [el];
  if (el.tagName === "INPUT" && el.name) {
    els = Array.from(root.querySelectorAll("input")).filter(
      e => e.type === el.type && e.name === el.name && e.form === el.form);
  } else if (aria === "radio" || aria === "checkbox") {
    const box = el.closest("[role=radiogroup], [role=group], fieldset");
    if (box) els = Array.from(box.querySelectorAll('[role="' + aria + '"]'));
  }

  const clean = t => (t || "").replace(/\s+/g, " ").trim();
  const optionLabel = e => clean((e.labels && e.labels[0] && e.labels[0].textContent)
    || (e.closest("label") || {}).textContent || e.getAttribute("aria-label")
    || (aria ? e.textContent : "") || e.value);

  // la domanda si cerca solo in contenitori che non hanno scelte di altri gruppi
  const alien = box => Array.from(box.querySelectorAll(
    "input[type=radio], input[type=checkbox], [role=radio], [role=checkbox]")).some(e => !els.includes(e));
  const question = () => {
    const fieldset = el.closest("fieldset");
    const legend = fieldset && !alien(fieldset) && fieldset.querySelector("legend");
    if (legend) return clean(legend.textContent);
    let box = el.parentElement;
    for (let i = 0; i < 6 && box && !alien(box); i++, box = box.parentElement) {
      if (!els.every(e => box.contains(e))) continue;
      if (box.getAttribute("aria-label")) return clean(box.getAttribute("aria-label"));
      const by = box.getAttribute("aria-labelledby");
      const ref = by && root.getElementById && root.getElementById(by.split(" ")[0]);
      if (ref) return clean(ref.textContent);
      const found = Array.from(box.querySelectorAll('.application-label, .question-label, .field-label, '
        + '[class*="label"]:not(label), legend, [data-qa="question-text"], [class*="question-text"]'))
        .find(n => !els.some(e => n.contains(e) || (e.labels && Array.from(e.labels).some(l => l.contains(n)))));
      const text = found && clean(found.textContent);
      if (text && text.length < 300) return text;
    }
    return null;
  };

  const isStableId = id => !!id && !/^[0-9a-f]{8}-[0-9a-f]{4}-/i.test(id)
    && !/^(input|field|element|item|ctrl|ctl|comp|widget)[-_]?\d+$/i.test(id) && !/^\d+$/.test(id)
    && !(id.length < 12 && /^[a-zA-Z0-9_-]+$/.test(id) && !/[a-z]{3,}[A-Z]|[a-z]{3,}$|[A-Z][a-z]{3,}/.test(id));
  const quoted = t => t.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
  const selectors = e => {
    const tag = e.tagName.toLowerCase(), out = [];
    const auto = e.getAttribute("data-automation-id");
    if (auto) out.push('[data-automation-id="' + quoted(auto) + '"]');
    if (e.name && e.getAttribute("value")) {
      out.push(tag + '[name="' + quoted(e.name) + '"][value="' + quoted(e.value) + '"]');
    }
    if (e.name) out.push(tag + '[name="' + quoted(e.name) + '"]');
    if (isStableId(e.id)) out.push("#" + CSS.escape(e.id));
    const text = optionLabel(e);
    if (text && text.length < 50) {
      if (aria && e.getAttribute("aria-label")) out.push('[role="' + aria + '"][aria-label="' + quoted(text) + '"]');
      else if (e.closest("label")) out.push('label:text-is("' + quoted(text) + '") input');
    }
    return out;
  };

  return {question: question(), options: els.map(e => ({label: optionLabel(e), selectors: selectors(e)}))};
}"""


def read_group(target: Any) -> OptionGroup:
    """La domanda e le opzioni del gruppo di radio o caselle a cui appartiene `target` (anche ARIA)."""
    found = target.evaluate(_GROUP_JS)
    frame = target.element_handle(timeout=_TIMEOUT_MS).owner_frame()
    options = [GroupOption(o["label"], next((s for s in o["selectors"] if frame.locator(s).count() == 1), None))
               for o in found["options"]]
    return OptionGroup(found["question"] or None, options)
