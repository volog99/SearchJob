"""Scheda compilata a mano (spec 2026-11-10 §1): dati personali, disponibilità e voci degli elenchi.

Si salva solo ciò che scrive l'utente: niente AI, niente completamenti. Spazi tolti, vuoto = `null`.
Le voci si modificano con il controllo `before` (la voce come la vedeva il client): se la scheda è cambiata
nel frattempo (doppio clic, `auto_accept`) si alza `SheetChanged` e la route risponde 409.
"""

import re
from typing import Any

from pydantic import BaseModel, ValidationError

from searchjob.profiles.sheet import _LISTS, Patch, Sheet, Source, apply_patch

LIST_SECTIONS = tuple(_LISTS)
SHORT, LONG, MAX_POINTS = 200, 2000, 30
LONG_FIELDS = {"summary"}  # descrizione dell'esperienza e presentazione breve
BASICS_FIELDS = ("name", "label", "email", "phone", "url", "summary", "birthDate", "citizenship")
LOCATION_FIELDS = ("address", "postalCode", "city", "region", "countryCode")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InvalidValue(ValueError):
    """Dati non validi: la route risponde 422 con questo messaggio."""


class UnknownSection(LookupError):
    """La route risponde 404."""


class SheetChanged(Exception):
    """La route risponde 409."""


CHANGED_MESSAGE = ("La scheda è cambiata nel frattempo (per esempio per un documento appena letto). "
                   "Riapri la voce e riprova.")
UNKNOWN_MESSAGE = "Sezione della scheda sconosciuta"


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, list):
        return [c for c in (_clean(v) for v in value) if c is not None]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


def _check(field: str, value: Any) -> None:
    limit = LONG if field in LONG_FIELDS else SHORT
    if isinstance(value, str) and len(value) > limit:
        raise InvalidValue(f"Testo troppo lungo (massimo {limit} caratteri)")
    if isinstance(value, list):
        if len(value) > MAX_POINTS:
            raise InvalidValue(f"Troppi elementi (massimo {MAX_POINTS})")
        for v in value:
            _check("", v)


def _filled(value: Any) -> bool:
    if isinstance(value, list):
        return any(_filled(v) for v in value)
    return value is not None and value is not False


ITEM_META = {"source", "manual_fields"}  # non li scrive il client: il segno «inserito a mano» lo mette il server


def public_item(item: BaseModel) -> dict[str, Any]:
    """La voce come la vede il client: senza `source` né segni, con tutti i campi."""
    return item.model_dump(mode="json", exclude=ITEM_META)


def _section(section: str) -> type[BaseModel]:
    if section not in _LISTS:
        raise UnknownSection(UNKNOWN_MESSAGE)
    return _LISTS[section]


def _item_value(section: str, value: Any) -> dict[str, Any]:
    model = _section(section)
    if not isinstance(value, dict):
        raise InvalidValue("La voce va inviata come oggetto")
    cleaned = {k: v for k, v in _clean(value).items() if k in model.model_fields and k not in ITEM_META}
    for k, v in cleaned.items():
        _check(k, v)
    try:
        item = public_item(model.model_validate(cleaned))
    except ValidationError as exc:
        raise InvalidValue(f"Dati non validi: {exc.errors()[0]['msg']}") from None
    if not any(_filled(v) for v in item.values()):
        raise InvalidValue("Scrivi almeno un campo")
    return item


def _same(section: str, current: BaseModel, before: Any) -> bool:
    if not isinstance(before, dict):
        return False
    try:
        seen = _LISTS[section].model_validate({k: v for k, v in before.items() if k not in ITEM_META})
    except ValidationError:
        return False
    return public_item(seen) == public_item(current)


def _checked_index(sheet: Sheet, section: str, index: int, before: Any) -> list[Any]:
    _section(section)
    items = list(getattr(sheet, section))
    if not 0 <= index < len(items) or not _same(section, items[index], before):
        raise SheetChanged(CHANGED_MESSAGE)
    return items


def add_item(sheet: Sheet, section: str, value: Any) -> Sheet:
    item = _item_value(section, value)
    return apply_patch(sheet, Patch(op="add", path=section, value=item, source=Source(manual=True)))


def update_item(sheet: Sheet, section: str, index: int, before: Any, value: Any) -> Sheet:
    """Sostituisce l'intera voce: diventa dell'utente e perde il legame con il documento."""
    current = _checked_index(sheet, section, index, before)[index]
    item = _item_value(section, value)
    old, marked = public_item(current), set(current.manual_fields)
    for key, v in item.items():  # come per i dati personali: segno solo sui campi cambiati (regola 143)
        if not _filled(v):
            marked.discard(key)
        elif v != old.get(key):
            marked.add(key)
    item = {**item, "manual_fields": sorted(marked)}
    return apply_patch(sheet, Patch(op="update", path=f"{section}/{index}", value=item, source=Source(manual=True)))


def restore_item(sheet: Sheet, section: str, index: int, before: Any, original: Any) -> Sheet:
    """«Annulla» di una modifica: rimette la voce com'era, con provenienza e segni, solo se `before` è ancora la
    voce appena salvata (altrimenti `SheetChanged`: niente si scrive alla cieca)."""
    items = _checked_index(sheet, section, index, before)
    if not isinstance(original, dict):
        raise InvalidValue("La voce va inviata come oggetto")
    try:
        items[index] = _section(section).model_validate(original)
    except ValidationError:
        raise InvalidValue("Dati non validi") from None
    return sheet.model_copy(update={section: items})


def remove_item(sheet: Sheet, section: str, index: int, before: Any) -> Sheet:
    items = _checked_index(sheet, section, index, before)
    del items[index]
    return sheet.model_copy(update={section: items})


def update_basics(sheet: Sheet, value: Any) -> Sheet:
    """Unisce i campi inviati a quelli presenti; «inserito da te» solo per i valori cambiati (regola 143)."""
    if not isinstance(value, dict):
        raise InvalidValue("I dati personali vanno inviati come oggetto")
    value = _clean(value)
    fields = {k: value[k] for k in BASICS_FIELDS if k in value}
    location = value.get("location") if isinstance(value.get("location"), dict) else {}
    location = {k: location[k] for k in LOCATION_FIELDS if k in location}
    for k, v in {**fields, **location}.items():
        _check(k, v)
    if fields.get("email") and not _EMAIL.match(fields["email"]):
        raise InvalidValue("Controlla l'email (esempio: nome@dominio.it)")
    old = sheet.basics.model_dump(mode="json")
    marked = set(sheet.basics.manual_fields)
    sent = {**fields, **{f"location.{k}": v for k, v in location.items()}}
    for key, v in sent.items():
        before = old["location"].get(key[9:]) if key.startswith("location.") else old.get(key)
        if v is None:
            marked.discard(key)
        elif v != before:
            marked.add(key)
    patch = {**fields, "location": location, "manual_fields": sorted(marked)}
    return apply_patch(sheet, Patch(op="update", path="basics", value=patch, source=Source(manual=True)))


def set_availability(sheet: Sheet, value: Any) -> Sheet:
    if isinstance(value, dict):
        value = value.get("value")
    if value is not None and not isinstance(value, str):
        raise InvalidValue("La disponibilità è un testo")
    text = _clean(value)
    _check("disponibilita", text)
    return sheet.model_copy(update={"disponibilita": text})


def replace_section(sheet: Sheet, section: str, value: Any) -> Sheet:
    """`PUT …/sheet/{section}` (studio «Crea CV»): un elenco si sostituisce tutto, i dati personali si uniscono."""
    if section == "basics":
        return update_basics(sheet, value)
    if section == "disponibilita":
        return set_availability(sheet, value)
    _section(section)
    if not isinstance(value, list):
        raise InvalidValue("Questa sezione è un elenco")
    items = []
    for item in value:
        if isinstance(item, dict) and not (item.get("source") or {}).get("document_id"):
            item = {**item, "source": {**(item.get("source") or {}), "manual": True}}
        items.append(item)
    try:
        return Sheet.model_validate({**sheet.model_dump(mode="json"), section: items})
    except ValidationError as exc:
        raise InvalidValue(f"Dati non validi: {exc.errors()[0]['msg']}") from None


def initial_sheet(full_name: str | None) -> dict[str, Any]:
    """Scheda di un profilo nuovo: il nome della procedura guidata va in `basics.name`, «inserito da te»."""
    if not _clean(full_name):
        return {}
    return update_basics(Sheet(), {"name": full_name}).model_dump(mode="json", exclude_none=True,
                                                                     exclude_defaults=True)
