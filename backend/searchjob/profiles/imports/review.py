"""Anteprima e scelta delle voci importate: nulla si sovrascrive senza la conferma dell'utente (spec C §2.4).

Ogni voce è «nuovo», «doppione» (uguale a una già nella scheda: non si ripete) o «conflitto» (stessa ditta, scuola,
competenza… con valori diversi, o un dato personale già scritto diverso). Un conflitto entra solo con `replace`.
Stato e conflitti si ricalcolano qui, mai fidandosi del client.
"""

from typing import Any, Literal

from pydantic import BaseModel

from searchjob.profiles.imports.common import LIST_PATHS, ImportItem, Origin, clean
from searchjob.profiles.sheet import Patch, Sheet, Source, apply_patch, conflicts

Status = Literal["nuovo", "doppione", "conflitto"]


class ImportPreviewItem(ImportItem):
    status: Status
    current: dict[str, Any] | None = None  # la voce o il dato che verrebbe sostituito


class ImportChoice(ImportItem):
    replace: bool = False  # l'utente ha confermato di sostituire il dato già presente


class ImportSummary(BaseModel):
    added: int = 0
    replaced: int = 0
    skipped: int = 0  # doppioni, conflitti non confermati, voci vuote


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, list) or isinstance(b, list):
        return sorted(str(x).strip().lower() for x in a or []) == sorted(str(x).strip().lower() for x in b or [])
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def _check(path: str) -> None:
    if path != "basics" and path not in LIST_PATHS:
        raise ValueError(f"Sezione non importabile: {path}")


def classify(sheet: Sheet, item: ImportItem) -> tuple[Status, str | None, dict[str, Any] | None]:
    """(stato, punto della scheda da sostituire, valore attuale) di una voce rispetto alla scheda."""
    _check(item.path)
    if item.path == "basics":
        current = sheet.basics.model_dump(mode="json")
        pairs = [(k, v, current.get(k)) for k, v in item.value.items() if k != "location"]
        location = current.get("location") or {}
        pairs += [(f"location.{k}", v, location.get(k)) for k, v in (item.value.get("location") or {}).items()]
        filled = [(k, v, c) for k, v, c in pairs if v and c]
        if any(not _same(v, c) for _, v, c in filled):
            return "conflitto", "basics", {k: c for k, _, c in filled}
        return ("doppione" if filled and len(filled) == len(pairs) else "nuovo"), None, None
    items = [i.model_dump(mode="json", exclude={"source"}) for i in getattr(sheet, item.path)]
    if any(all(_same(existing.get(k), v) for k, v in item.value.items()) for existing in items):
        return "doppione", None, None
    found = conflicts(sheet, Patch(op="add", path=item.path, value=item.value))
    if found:
        return "conflitto", found[0].path, found[0].current
    return "nuovo", None, None


def preview(sheet: Sheet, items: list[ImportItem]) -> list[ImportPreviewItem]:
    out = []
    for item in items:
        status, _, current = classify(sheet, item)
        out.append(ImportPreviewItem(path=item.path, value=item.value, status=status, current=current))
    return out


def _fill_empty(sheet: Sheet, value: dict[str, Any]) -> dict[str, Any]:
    """Dati personali senza conferma: solo i campi ancora vuoti."""
    current = sheet.basics.model_dump(mode="json")
    out = {k: v for k, v in value.items() if k != "location" and not current.get(k)}
    location = {k: v for k, v in (value.get("location") or {}).items() if not (current.get("location") or {}).get(k)}
    return {**out, "location": location} if location else out


def apply_choices(sheet: Sheet, origin: Origin, choices: list[ImportChoice]) -> tuple[Sheet, ImportSummary]:
    """Applica le voci scelte. I conflitti si cercano nella scheda com'era prima dell'importazione (due posti
    nella stessa ditta dallo stesso file non si escludono a vicenda), i doppioni anche tra le voci appena entrate."""
    original, summary, source = sheet, ImportSummary(), Source(origin=origin)
    for choice in choices:
        value = clean({k: v for k, v in choice.value.items() if k not in ("source", "manual_fields")})
        _check(choice.path)
        if not value:
            summary.skipped += 1
            continue
        item = ImportItem(path=choice.path, value=value)
        status, target, _ = classify(original, item)
        if status == "conflitto" and choice.replace:
            path = target or "basics"
            sheet = apply_patch(sheet, Patch(op="update", path=path, value=value, source=source))
            summary.replaced += 1
            continue
        if status == "conflitto" or classify(sheet, item)[0] == "doppione":
            summary.skipped += 1
            continue
        if choice.path == "basics":
            value = _fill_empty(sheet, value)
            if not value:
                summary.skipped += 1
                continue
            sheet = apply_patch(sheet, Patch(op="update", path="basics", value=value, source=source))
        else:
            sheet = apply_patch(sheet, Patch(op="add", path=choice.path, value=value, source=source))
        summary.added += 1
    return sheet, summary
