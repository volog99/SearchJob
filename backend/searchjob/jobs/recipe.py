"""Ricetta di lettura di un sito (spec Fonti intelligenti §4): solo selettori CSS e attributi, nessun codice.

Il motore usa parsel (`::text`, `::attr(...)`); nessuna chiamata AI."""

from collections.abc import Callable
from typing import Any, Literal
from urllib.parse import quote_plus, urljoin, urlsplit

import httpx
from parsel import Selector
from parsel.csstranslator import HTMLTranslator
from pydantic import BaseModel, ConfigDict, Field, field_validator

Attr = Literal["text", "href", "html", "datetime"]
URL_FIELDS = ("url", "apply_url", "email", "phone")
MAX_DETAILS = 30  # pagine di dettaglio lette per giro, per rispetto del sito


def _safe_selector(value: str) -> str:
    low = value.lower()
    if "<" in value or ">" in value.replace(" > ", "") or "javascript:" in low:
        raise ValueError("Selettore non ammesso")
    try:
        HTMLTranslator().css_to_xpath(value)  # «div:first», parentesi aperte…: rifiutati qui, non a metà lettura
    except Exception as exc:  # noqa: BLE001 - cssselect solleva errori di sintassi e di espressione
        raise ValueError(f"Selettore non valido: {value}") from exc
    return value


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FieldSel(_Strict):
    css: str = Field(min_length=1, max_length=300)
    attr: Attr = "text"

    _check = field_validator("css")(_safe_selector)


class ListFields(_Strict):
    title: FieldSel
    url: FieldSel
    company: FieldSel | None = None
    location: FieldSel | None = None
    date: FieldSel | None = None
    salary: FieldSel | None = None


class DetailFields(_Strict):
    description: FieldSel | None = None
    email: FieldSel | None = None
    phone: FieldSel | None = None
    contact_name: FieldSel | None = None
    apply_url: FieldSel | None = None


class Detail(_Strict):
    fields: DetailFields


class Pagination(_Strict):
    next: str = Field(min_length=1, max_length=300)
    max_pages: int = Field(default=3, ge=1, le=10)

    _check = field_validator("next")(_safe_selector)


class LoginStep(_Strict):
    """Un passo dopo l'accesso (accetta i cookie, apri «Offerte»): mai un campo da compilare, mai una credenziale."""
    action: Literal["click", "wait_for"]
    css: str = Field(min_length=1, max_length=300)

    _check = field_validator("css")(_safe_selector)


class Login(_Strict):
    """Accesso di un sito con area riservata: l'utente accede da sé nella finestra; qui solo come si riconosce
    l'accesso. Nessuna password, nessun cookie."""
    url: str = Field(max_length=1000)
    logged_in: str | None = Field(default=None, min_length=1, max_length=300)  # c'è solo dopo l'accesso (es. «Esci»)
    steps: list[LoginStep] = Field(default_factory=list, max_length=5)

    @field_validator("logged_in")
    @classmethod
    def _selector(cls, value: str | None) -> str | None:
        return None if value is None else str(_safe_selector(value))

    @field_validator("url")
    @classmethod
    def _http(cls, value: str) -> str:
        if not value.lower().startswith(("http://", "https://")):
            raise ValueError("L'accesso deve partire da una pagina http(s)")
        return value


class Recipe(_Strict):
    version: Literal[1] = 1
    start_url: str = Field(max_length=1000)
    render: Literal["http", "browser"] = "http"
    list_item: str = Field(min_length=1, max_length=300)
    fields: ListFields
    detail: Detail | None = None
    pagination: Pagination | None = None
    login: Login | None = None

    _check = field_validator("list_item")(_safe_selector)

    @field_validator("start_url")
    @classmethod
    def _http(cls, value: str) -> str:
        if not value.lower().startswith(("http://", "https://")):
            raise ValueError("La ricetta deve partire da una pagina http(s)")
        return value


def _extract(node: Selector, sel: FieldSel, base: str) -> str | None:
    found = node.css(sel.css)
    if not found:
        return None
    first = found[0]
    if sel.attr == "html":
        value = first.get()
    elif sel.attr == "text":
        value = " ".join(t.strip() for t in first.css("*::text").getall() if t.strip())
    else:
        value = first.attrib.get(sel.attr) or (" ".join(first.css("*::text").getall()).strip()
                                               if sel.attr == "datetime" else None)
    value = (value or "").strip()
    if not value:
        return None
    if sel.attr == "href":
        if value.lower().startswith("javascript:"):
            return None
        if not value.lower().startswith(("mailto:", "tel:")):
            value = urljoin(base, value)
    return value


def _fields(node: Selector, fields: BaseModel, base: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for name in type(fields).model_fields:
        sel = getattr(fields, name)
        if sel is not None and (value := _extract(node, sel, base)) is not None:
            out[name] = value
    return out


def run_recipe(recipe: Recipe, fetch: Callable[[str], str], query: str, location: str, *,
               max_details: int = MAX_DETAILS) -> list[dict[str, Any]]:
    """Legge la lista (con paginazione) e, se previsto, le pagine di dettaglio."""
    url: str | None = (recipe.start_url.replace("{query}", quote_plus(query or ""))
                       .replace("{location}", quote_plus(location or "")))  # niente .format: «{» letterale ok
    site = _site(url or "")
    pages = recipe.pagination.max_pages if recipe.pagination else 1
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    while url and len(seen) < pages and url not in seen:
        seen.add(url)
        page = Selector(text=fetch(url) or "<html></html>")
        items += [_fields(node, recipe.fields, url) for node in page.css(recipe.list_item)]
        nxt = page.css(recipe.pagination.next).attrib.get("href") if recipe.pagination else None
        url = urljoin(url, nxt) if nxt and not nxt.lower().startswith("javascript:") else None
        url = url if url and _site(url) == site else None  # la paginazione resta sul sito
    items = [i for i in items if not i.get("url") or _site(i["url"]) == site]  # niente portali esterni
    if recipe.detail:
        for item in [i for i in items if i.get("url")][:max_details]:
            try:
                detail = Selector(text=fetch(item["url"]) or "<html></html>")
            except (PermissionError, OSError, ValueError, httpx.HTTPError):
                continue  # una pagina in 404 o vietata non ferma la fonte: resta il dato della lista
            item.update(_fields(detail, recipe.detail.fields, item["url"]))
    return items


def _site(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def validate_run(items: list[dict[str, Any]]) -> bool:
    """Valida se la lista non è vuota e almeno l'80% degli elementi ha titolo e indirizzo."""
    if not items:
        return False
    complete = sum(1 for i in items if i.get("title") and i.get("url"))
    return complete >= 0.8 * len(items)
