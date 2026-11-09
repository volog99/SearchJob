"""Lettura dei campi di un form dallo snapshot di accessibilità per l'AI di Playwright
(`aria_snapshot(mode="ai")`, riferimenti [ref=eN] usati con `page.get_by_ref`)."""

import re
from dataclasses import dataclass, field
from typing import Any

from searchjob.applications.forms.fields import FormField

_LINE = re.compile(r'^(?P<indent>\s*)- (?P<role>[a-z]+)(?: "(?P<name>(?:[^"\\]|\\.)*)")?(?P<attrs>(?: \[[^\]]+\])*):?\s*$')
_INFO_JS = """el => ({tag: el.tagName.toLowerCase(), type: (el.type || '').toLowerCase(),
  required: !!(el.required || el.getAttribute('aria-required') === 'true'
               || [...el.querySelectorAll('input')].some(i => i.required)),
  hidden: !(el.offsetWidth || el.offsetHeight || el.getClientRects().length)})"""
NEXT = re.compile(r"^(avanti|continua|prosegui|next|continue|successivo)\b", re.I)
SUBMIT = re.compile(r"(invia|candidati|candidatura|submit|apply|conferma|send)", re.I)


@dataclass
class Snapshot:
    fields: list[FormField] = field(default_factory=list)
    option_refs: dict[str, dict[str, str]] = field(default_factory=dict)  # ref del gruppo → opzione → ref
    buttons: dict[str, str] = field(default_factory=dict)  # testo del pulsante → ref


def _parse(text: str) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip("'") if line.strip().startswith("- '") else line
        m = _LINE.match(line.replace("- '", "- ", 1).rstrip("'"))
        if not m:
            continue
        ref = re.search(r"\[ref=(e\d+)\]", m.group("attrs") or "")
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
                snap.fields.append(FormField(ref=ref, role=role, label=name, required=required,
                                             options=list(snap.option_refs[ref]), kind="radio"))
            continue
        if role == "button":
            if info["tag"] == "input" and info["type"] == "file":
                snap.fields.append(FormField(ref=ref, role=role, label=name, required=info["required"], kind="file"))
            else:
                snap.buttons[name] = ref
            continue
        if role == "combobox":
            options = [c["name"] for c in children if c["role"] == "option"]
            snap.fields.append(FormField(ref=ref, role=role, label=name, required=info["required"],
                                         options=options, kind="select"))
            continue
        kind = "checkbox" if role == "checkbox" else (
            "textarea" if info["tag"] == "textarea" else info["type"] if info["type"] in ("email", "tel") else "text")
        snap.fields.append(FormField(ref=ref, role=role, label=name, required=info["required"], kind=kind))
    return snap
