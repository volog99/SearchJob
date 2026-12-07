"""Localizzatori di un campo per la ricetta (spec invio automatico §4.3), in ordine di preferenza: ruolo e nome dallo
snapshot, poi etichetta, CSS stabile e testo da `locators.js` (eseguito nella pagina). Nessun valore del profilo
(`drop_values`) e nessun riferimento `[ref=eN]`, che cambia a ogni pagina."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from searchjob.applications.forms.fields import FormField
from searchjob.applications.forms.recipe import Locator, drop_values

# senza le righe di commento: a Playwright arriva solo la funzione
_JS = "\n".join(line for line in Path(__file__).with_name("locators.js").read_text(encoding="utf-8").splitlines()
                if not line.lstrip().startswith("//"))


def fallback_locators(handle: Any) -> list[Locator]:
    """Etichetta, CSS e testo calcolati nella pagina sull'elemento (`Locator` di Playwright o `ElementHandle`)."""
    found: list[Locator] = []
    for raw in handle.evaluate(_JS) or []:
        try:
            found.append(Locator(by=raw["by"], value=raw["value"]))
        except (ValidationError, KeyError, TypeError):
            continue  # un'etichetta vuota o strana non ferma la ricetta: resta il resto
    return found


def locators_for(page: Any, field: FormField, known: Iterable[str | None] = ()) -> list[Locator]:
    """Tutti i localizzatori del campo dello snapshot, senza doppioni e senza valori del profilo."""
    found: list[Locator] = []
    if field.label.strip():
        found.append(Locator(by="role", value=field.role, name=field.label))
    for loc in fallback_locators(page.get_by_ref(field.ref)):
        if loc not in found:
            found.append(loc)
    return drop_values(found, known)


def find(scope: Any, loc: Locator) -> Any:
    """Il `Locator` di Playwright (pagina o `frame_locator`) per un localizzatore della ricetta. Niente XPath."""
    if loc.by == "role":
        return scope.get_by_role(loc.value, name=loc.name, exact=True)
    if loc.by == "label":
        return scope.get_by_label(loc.value, exact=True)
    if loc.by == "text":
        return scope.get_by_text(loc.value, exact=True)
    return scope.locator(loc.value)
