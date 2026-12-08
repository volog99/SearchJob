"""Lettura dei campi di un form dallo snapshot di accessibilità per l'AI di Playwright
(`aria_snapshot(mode="ai")`, riferimenti [ref=eN] usati con `page.get_by_ref`)."""

import re
from dataclasses import dataclass, field
from typing import Any

from searchjob.applications.forms import consent
from searchjob.applications.forms.fields import FormField

_LINE = re.compile(r'^(?P<indent>\s*)- (?P<role>[a-z]+)(?: "(?P<name>(?:[^"\\]|\\.)*)")?(?P<attrs>(?: \[[^\]]+\])*)(?::(?: .*)?)?\s*$')
# il valore già scritto in un campo (`- textbox "Nome" [ref=e3]: Lucia`) non entra mai nel nome: un campo precompilato
# resta nello snapshot, così l'impronta del passo non cambia da un profilo all'altro
_INFO_JS = """el => ({tag: el.tagName.toLowerCase(), type: (el.type || '').toLowerCase(), form: !!el.form,
  required: !!(el.required || el.getAttribute('aria-required') === 'true'
               || [...el.querySelectorAll('input')].some(i => i.required)),
  hidden: !(el.offsetWidth || el.offsetHeight || el.getClientRects().length),
  filled: ['input', 'textarea'].includes(el.tagName.toLowerCase())
          && !['checkbox', 'radio', 'file', 'submit', 'button', 'hidden'].includes((el.type || '').toLowerCase())
          && !!el.value,
  files: el.files ? el.files.length : 0})"""
# `filled` e `files` dicono solo SE un campo è già scritto o caricato (`FormField.prefilled`), mai il valore
# Casella o gruppo di scelte: il testo vicino (aria-describedby, il contenitore più largo senza altri campi e il
# paragrafo subito sopra), dove spesso sta il consenso vero (`forms/consent.py`), e lo stato già spuntato dal sito
# (per un gruppo o un menu: il testo dell'opzione scelta)
_NEAR_JS = """el => {
  const controls = 'input:not([type=hidden]), select, textarea, button, [role=checkbox], [role=radio], '
                   + '[role=combobox], [role=textbox]';
  const text = n => ((n && n.innerText) || '').replace(/\\s+/g, ' ').trim();
  const alone = n => ![...n.querySelectorAll(controls)].some(c => c !== el && !el.contains(c) && !c.contains(el));
  const parts = (el.getAttribute('aria-describedby') || '').split(' ').filter(Boolean)
    .map(id => text(document.getElementById(id)));
  let box = el;
  while (box.parentElement && !['FORM', 'BODY'].includes(box.parentElement.tagName) && alone(box.parentElement)) {
    box = box.parentElement;
  }
  const before = box.previousElementSibling;
  if (before && alone(before)) parts.push(text(before));
  parts.push(text(box));
  const picked = [...el.querySelectorAll('input:checked')].concat(el.matches('input:checked') ? [el] : []);
  return {near: parts.filter(Boolean).join(' ').slice(0, 4000),
          checked: el.getAttribute('aria-checked') === 'true' || picked.some(i => i.type === 'checkbox'),
          picked: picked.filter(i => i.type === 'radio').map(i => text(i.labels && i.labels[0]) || i.value)
            .concat([...el.querySelectorAll('[role=radio][aria-checked=true]')].map(text))
            .concat(el.tagName === 'SELECT' ? [...el.selectedOptions].map(o => (o.text || o.value).trim())
                    : el.matches('input[role=combobox]') ? [el.value] : [])};
}"""
NEXT = re.compile(r"^(avanti|continua|prosegui|next|continue|successivo)\b", re.I)
SUBMIT = re.compile(r"(invia|candidati|candidatura|submit|apply|conferma|send)", re.I)
NOT_SUBMIT = re.compile(r"linkedin|indeed|google|facebook|annulla|cancel|elimina|ritira|withdraw|newsletter|"
                        r"accedi|login|registrati|salva|bozza|conferma (la )?(tua )?e.?mail", re.I)


@dataclass
class Snapshot:
    fields: list[FormField] = field(default_factory=list)
    option_refs: dict[str, dict[str, str]] = field(default_factory=dict)  # ref del gruppo → opzione → ref
    buttons: dict[str, str] = field(default_factory=dict)  # testo del pulsante → ref
    form_submits: set[str] = field(default_factory=set)  # pulsanti type=submit dentro un <form>
    order: list[str] = field(default_factory=list)  # ref di campi e pulsanti in ordine di documento (impronta)

    def submit_ref(self) -> str | None:
        """Il pulsante d'invio, solo se è uno e certo: mai «Apply with LinkedIn», «Annulla candidatura» e simili."""
        names = [n for n in self.buttons if SUBMIT.search(n) and not NOT_SUBMIT.search(n)]
        if len(names) > 1:
            names = [n for n in names if n in self.form_submits]
        return self.buttons[names[0]] if len(names) == 1 else None


def _parse(text: str) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip("'") if line.strip().startswith("- '") else line
        m = _LINE.match(line.replace("- '", "- ", 1).rstrip("'"))
        if not m:
            continue
        # `f<n>e<m>`: dopo una navigazione nella stessa pagina (e negli iframe) Playwright mette il numero del frame
        ref = re.search(r"\[ref=((?:f\d+)?e\d+)\]", m.group("attrs") or "")
        name = (m.group("name") or "").replace('\\"', '"')
        nodes.append({"indent": len(m.group("indent")), "role": m.group("role"), "name": name,
                      "ref": ref.group(1) if ref else None})
    return nodes


def read_fields(page: Any) -> Snapshot:
    snap = Snapshot()
    nodes = _parse(page.locator("body").aria_snapshot(mode="ai"))
    for i, node in enumerate(nodes):
        role, ref, name = node["role"], node["ref"], node["name"]
        if not ref or role not in ("textbox", "combobox", "checkbox", "group", "radiogroup", "button", "spinbutton"):
            continue
        info = page.get_by_ref(ref).evaluate(_INFO_JS)
        if info["hidden"]:
            continue
        snap.order.append(ref)
        children = []
        for later in nodes[i + 1:]:  # nodi annidati sotto questo, fino al primo allo stesso livello
            if later["indent"] <= node["indent"]:
                break
            children.append(later)
        if role in ("group", "radiogroup"):
            radios = [c for c in children if c["role"] == "radio" and c["ref"]]
            if radios:
                snap.option_refs[ref] = {c["name"]: c["ref"] for c in radios}
                required = any(page.get_by_ref(c["ref"]).evaluate(_INFO_JS)["required"] for c in radios)
                near = page.get_by_ref(ref).evaluate(_NEAR_JS)
                snap.fields.append(FormField(ref=ref, role=role, label=name, required=required,
                                             options=list(snap.option_refs[ref]), kind="radio", near=near["near"],
                                             checked=any(consent.assents(p) for p in near["picked"])))
            continue
        if role == "button":
            if info["tag"] == "input" and info["type"] == "file":
                snap.fields.append(FormField(ref=ref, role=role, label=name, required=info["required"], kind="file",
                                             prefilled=bool(info.get("files"))))
            else:
                snap.buttons[name] = ref
                if info["type"] == "submit" and info["form"]:
                    snap.form_submits.add(name)
            continue
        if role == "combobox":
            options = [c["name"] for c in children if c["role"] == "option"]
            near = page.get_by_ref(ref).evaluate(_NEAR_JS)  # un «Sì» già scelto a un consenso conta come spuntato
            snap.fields.append(FormField(ref=ref, role=role, label=name, required=info["required"],
                                         options=options, kind="select", prefilled=bool(info.get("filled")),
                                         near=near["near"], checked=any(consent.assents(p) for p in near["picked"])))
            continue
        kind = "checkbox" if role == "checkbox" else (
            "textarea" if info["tag"] == "textarea" else info["type"] if info["type"] in ("email", "tel") else "text")
        near = page.get_by_ref(ref).evaluate(_NEAR_JS) if kind == "checkbox" else {"near": "", "checked": False}
        snap.fields.append(FormField(ref=ref, role=role, label=name, required=info["required"], kind=kind,
                                     prefilled=bool(info.get("filled")), near=near["near"], checked=near["checked"]))
    return snap
