# Idea adattata da Scrapling (relocate: ritrovare un elemento dopo un cambio di layout confrontando l'impronta
# salvata) e da anansi (fiducia per selettore). Nessun codice copiato: solo l'approccio.
"""Riparazione locale di una ricetta, senza AI: si cerca nella pagina nuova la struttura più simile a quella
letta l'ultima volta e si riscrivono i selettori."""

import re
from typing import Any

from parsel import Selector

from searchjob.jobs.recipe import Recipe, run_recipe, validate_run

_CLASS = re.compile(r"^[A-Za-z_-][\w-]*$")
MIN_ITEM_SCORE = 3.0
MIN_FIELD_SCORE = 3.0


def _classes(el: Any) -> list[str]:
    return sorted(c for c in (el.get("class") or "").split() if _CLASS.match(c))


def _sig(el: Any) -> dict[str, Any]:
    return {"tag": el.tag, "classes": _classes(el)} if el is not None else {"tag": "", "classes": []}


def _jaccard(a: list[str], b: list[str]) -> float:
    if not a and not b:
        return 1.0
    return len(set(a) & set(b)) / len(set(a) | set(b))


def _score(el: Any, entry: dict[str, Any]) -> float:
    parent = _sig(el.getparent())
    return ((2 if el.tag == entry["tag"] else 0) + 3 * _jaccard(_classes(el), entry["classes"])
            + (1 if parent["tag"] == entry["parent"]["tag"] else 0)
            + 2 * _jaccard(parent["classes"], entry["parent"]["classes"]))


def _css(el: Any) -> str:
    return el.tag + "".join("." + c for c in _classes(el))


def empty_listing(saved: dict[str, Any] | None, html: str) -> bool:
    """La pagina ha ancora il contenitore della lista (stessi tag e classi) senza link: lista vuota,
    non un sito cambiato. Senza classi sul contenitore non si può dire: si conta come fallimento."""
    parent = ((saved or {}).get("item") or {}).get("parent") or {}
    if not parent.get("tag") or not parent.get("classes"):
        return False
    css = parent["tag"] + "".join(f".{c}" for c in parent["classes"])
    boxes = Selector(text=html or "<html></html>").css(css)
    return bool(boxes) and not boxes.css("a[href]")  # con link dentro è un layout nuovo: si ripara


def fingerprint(recipe: Recipe, html: str) -> dict[str, Any]:
    """Impronta del primo elemento della lista e dei suoi campi (tag, classi, genitore)."""
    items = Selector(text=html or "<html></html>").css(recipe.list_item)
    if not items or not isinstance(items[0].root.tag, str):
        return {}
    item = items[0]
    fields: dict[str, Any] = {}
    for name in type(recipe.fields).model_fields:
        sel = getattr(recipe.fields, name)
        found = item.css(sel.css) if sel else []
        if found and isinstance(getattr(found[0].root, "tag", None), str):
            el = found[0].root
            fields[name] = {**_sig(el), "parent": _sig(el.getparent()), "attr": sel.attr}
    return {"item": {**_sig(item.root), "parent": _sig(item.root.getparent())}, "fields": fields}


def _field_css(item: Any, entry: dict[str, Any]) -> str | None:
    attr = entry["attr"]
    nodes = [d for d in item.iter() if isinstance(d.tag, str)
             and (attr not in ("href", "datetime") or d.get(attr) or attr == "datetime")]
    if not nodes:
        return None
    best = max(nodes, key=lambda d: _score(d, entry))
    if _score(best, entry) < MIN_FIELD_SCORE:
        return None
    parent = best.getparent()
    if best is not item and parent is not None and parent is not item and _classes(parent):
        return f"{_css(parent)} > {_css(best)}"
    return _css(best)


def repair(recipe: Recipe, fp: dict[str, Any] | None, html: str, base: str) -> Recipe | None:
    """Nuova ricetta che supera la convalida sulla pagina data, oppure None (serve l'AI)."""
    if not fp or not fp.get("item"):
        return None
    groups: dict[tuple[str, tuple[str, ...]], list[Any]] = {}
    for el in Selector(text=html or "<html></html>").root.iter():
        if isinstance(el.tag, str):
            groups.setdefault((el.tag, tuple(_classes(el))), []).append(el)
    ranked = sorted(((_score(els[0], fp["item"]), key) for key, els in groups.items() if len(els) >= 2),
                    reverse=True)
    for score, key in ranked[:3]:
        if score < MIN_ITEM_SCORE:
            break
        item = groups[key][0]
        fields = {name: {"css": css, "attr": entry["attr"]} for name, entry in fp["fields"].items()
                  if (css := _field_css(item, entry))}
        data = recipe.model_dump(exclude_none=True)
        try:
            candidate = Recipe.model_validate({**data, "list_item": _css(item), "fields": fields})
        except ValueError:
            continue  # manca titolo o indirizzo
        probe = candidate.model_copy(update={"detail": None, "pagination": None, "start_url": base})
        if validate_run(run_recipe(probe, lambda _u: html, "", "")):
            return candidate
    return None
