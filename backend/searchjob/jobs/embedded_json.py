# Adattato da njsparser/src/njsparser/parser/flight_data.py (github.com/novitae/njsparser, MIT, © 2024 аэт,
# commit 5c6d8a6171cde4302d98e06620e21e89d6a51f57): lettura di `self.__next_f` e delle righe del flusso RSC, senza
# orjson, pydantic e lxml; una riga rotta si salta invece di fermare tutto. `unflatten` adattato da devalue/src/parse.js
# (github.com/sveltejs/devalue, MIT, © 2018-19 contributori di devalue, commit 8983d523ab6b412cffac01e266a77d25fa7c17e5),
# con i revivers dei dati di Nuxt 3. File e licenze verificati alla fonte il 04/12/2026. Licenza MIT: «Permission is
# hereby granted, free of charge, to any person obtaining a copy of this software (...) The above copyright notice and
# this permission notice shall be included in all copies or substantial portions of the Software.»
"""Dati JSON che il sito scrive già nella pagina (spec js-formati §4), letti senza browser e senza AI:
`__NEXT_DATA__` (Next.js, Pages Router), `ng-state` (Angular), flight data di Next.js (App Router,
`self.__next_f.push`) e `__NUXT_DATA__` (Nuxt 3, array piatto a indici di devalue). Nessuna richiesta di rete;
uno script rotto o troppo grande si salta."""

import base64
import json
import math
import re
from typing import Any

MAX_SCRIPT = 2_000_000  # caratteri di uno script: oltre non si legge (come i corpi di `endpoint_probe`)

_INIT = re.compile(r"\(self\.__next_f\s?=\s?self\.__next_f\s?\|\|\s?\[\]\)\.push\((\[.+?\])\)")
_PAYLOAD = re.compile(r"self\.__next_f\.push\((\[.+)\)$")
_SPLIT = re.compile(rb"(?<!\\)\n[a-f0-9]*:")
_NG_ESCAPE = re.compile(r"&[^;]+;")
_NG = {"&a;": "&", "&q;": '"', "&s;": "'", "&l;": "<", "&g;": ">"}


def _scripts(html: str) -> list[tuple[str, str]]:
    """(id, testo) degli script della pagina."""
    from parsel import Selector

    page = Selector(text=html or "<html></html>")
    return [(s.attrib.get("id", ""), s.xpath("string()").get() or "") for s in page.css("script")]


def _loads(text: str) -> Any:
    if len(text) > MAX_SCRIPT:
        return None
    try:
        return json.loads(text)
    except (ValueError, RecursionError):  # anche JSON annidato oltre il limite di Python
        return None


def _ng_state(text: str) -> Any:
    """Stato di Angular: JSON, o con l'escape delle versioni vecchie (`&q;` per le virgolette)."""
    data = _loads(text)
    if data is None and "&q;" in text:
        data = _loads(_NG_ESCAPE.sub(lambda m: _NG.get(m.group(0), m.group(0)), text))
    return data


# --- flight data di Next.js (njsparser) -------------------------------------------------------------------------

def _flight_segments(scripts: list[str]) -> list[list[Any]]:
    out: list[list[Any]] = []
    started = False
    for text in scripts:
        text = text.strip()
        if not started and (init := _INIT.match(text)):
            started = True
            out.append(_loads(init.group(1)) or [])
        if payload := _PAYLOAD.match(text):
            out.append(_loads(payload.group(1)) or [])
    return out


def _flight_chunks(segments: list[list[Any]]) -> list[str]:
    """Come fa il client di Next.js: 0 apre il buffer, 1 aggiunge testo, 2 è lo stato dei moduli, 3 è base64."""
    chunks: list[str] = []
    for seg in segments:
        if not seg or not isinstance(seg[0], int):
            continue
        if seg[0] == 0:
            chunks = []
        elif seg[0] == 1 and len(seg) > 1 and isinstance(seg[1], str):
            chunks.append(seg[1])
        elif seg[0] == 3 and len(seg) > 1 and isinstance(seg[1], str):
            try:
                chunks.append(base64.b64decode(seg[1]).decode("utf-8", "replace"))
            except ValueError:
                continue
    return chunks


def _flight_rows(data: bytes) -> list[Any]:
    """Valori delle righe `<indice esadecimale>:<classe><valore>` del flusso RSC: JSON per le righe senza classe o
    con classe diversa da `I` (moduli) e `H` (suggerimenti), testo per le righe `T` (lunghezza in byte)."""
    values: list[Any] = []
    pos = 0
    while pos < len(data):
        colon = data.find(b":", pos)
        if colon == -1:
            break
        pos = colon + 1
        kind = b""
        while pos < len(data) and 65 <= data[pos] <= 90:  # A-Z
            kind += data[pos:pos + 1]
            pos += 1
        if kind == b"T":
            comma = data.find(b",", pos)
            try:
                size = int(data[pos:comma], 16) if comma != -1 else -1
            except ValueError:
                size = -1
            if size < 0:
                break
            values.append(data[comma + 1:comma + 1 + size].decode("utf-8", "replace"))
            pos = comma + 1 + size
            continue
        if end := _SPLIT.search(data, pos):
            raw, pos = data[pos:end.start()], end.start() + 1
        else:
            raw, pos = data[pos:].rstrip(b"\n"), len(data)
        if kind[:1] in (b"I", b"H") or not raw:
            continue
        try:
            values.append(json.loads(raw))
        except (ValueError, RecursionError):
            continue  # riga che non è JSON (o annidata oltre il limite): si salta, le altre restano
    return values


def flight_values(html: str) -> list[Any]:
    """Valori della flight data di Next.js (`self.__next_f`), o lista vuota."""
    segments = _flight_segments([text for _, text in _scripts(html) if "__next_f" in text])
    data = "".join(_flight_chunks(segments)).encode()
    return _flight_rows(data[:MAX_SCRIPT]) if data else []


# --- __NUXT_DATA__ (devalue) ------------------------------------------------------------------------------------

_UNDEFINED, _HOLE, _NAN, _POS_INF, _NEG_INF, _NEG_ZERO, _SPARSE = -1, -2, -3, -4, -5, -6, -7
_CONSTANTS = {_UNDEFINED: None, _NAN: math.nan, _POS_INF: math.inf, _NEG_INF: -math.inf, _NEG_ZERO: -0.0}
# revivers di Nuxt 3: i contenitori reattivi tengono il valore così com'è
_NUXT_WRAPPERS = ("ShallowReactive", "Reactive", "ShallowRef", "Ref", "NuxtError", "Island")
_NUXT_EMPTY = ("EmptyRef", "EmptyShallowRef")
_AS_STRING = ("Date", "RegExp", "URL", "URLSearchParams")


def _invalid() -> Any:
    raise ValueError("Dati devalue non validi")


def unflatten(parsed: Any) -> Any:
    """Valore ricostruito da un array piatto di devalue (`__NUXT_DATA__`); `ValueError` se non è valido. Tipi che non
    servono qui (array tipizzati, BigInt64...) diventano None invece di fermare la lettura."""
    if type(parsed) is int:
        return _CONSTANTS[parsed] if parsed in _CONSTANTS else _invalid()
    if not isinstance(parsed, list) or not parsed:
        _invalid()
    values: list[Any] = parsed
    hydrated: dict[int, Any] = {}

    def hydrate(index: Any) -> Any:
        if type(index) is not int:
            _invalid()
        if index in _CONSTANTS:
            return _CONSTANTS[index]
        if index in hydrated:
            return hydrated[index]
        if not 0 <= index < len(values):
            _invalid()
        value = values[index]
        if not isinstance(value, (list, dict)):
            hydrated[index] = value
        elif isinstance(value, dict):
            obj: dict[str, Any] = {}
            hydrated[index] = obj
            for key, child in value.items():
                if key == "__proto__":
                    _invalid()
                obj[key] = hydrate(child)
        elif value and isinstance(value[0], str):
            hydrated[index] = _typed(value, hydrate, index, hydrated)
        elif value and value[0] == _SPARSE:
            items: list[Any] = []
            hydrated[index] = items
            items.extend(hydrate(child) for child in value[3::2])
        else:
            array: list[Any] = []
            hydrated[index] = array
            array.extend(None if child == _HOLE else hydrate(child) for child in value)
        return hydrated[index]

    try:
        return hydrate(0)
    except RecursionError:
        _invalid()


def _typed(value: list[Any], hydrate: Any, index: int, hydrated: dict[int, Any]) -> Any:
    kind = value[0]
    if kind in _NUXT_WRAPPERS:
        return hydrate(value[1]) if len(value) > 1 else None
    if kind in _NUXT_EMPTY:
        return None
    if kind in _AS_STRING:
        return value[1] if len(value) > 1 else None
    if kind == "Set":
        out: list[Any] = []
        hydrated[index] = out
        out.extend(hydrate(child) for child in value[1:])
        return out
    if kind == "Map":
        mapping: dict[str, Any] = {}
        hydrated[index] = mapping
        for key, child in zip(value[1::2], value[2::2], strict=False):
            mapping[str(hydrate(key))] = hydrate(child)
        return mapping
    if kind == "null":
        plain: dict[str, Any] = {}
        hydrated[index] = plain
        for key, child in zip(value[1::2], value[2::2], strict=False):
            if not isinstance(key, str) or key == "__proto__":
                _invalid()
            plain[key] = hydrate(child)
        return plain
    if kind == "Object":
        return hydrate(value[1]) if len(value) > 1 else None
    if kind == "BigInt":
        try:
            return int(value[1])
        except (IndexError, TypeError, ValueError):
            return None
    return None  # array tipizzati, ArrayBuffer, Temporal, revivers sconosciuti


# --- tutto insieme ------------------------------------------------------------------------------------------------

def extract(html: str) -> list[Any]:
    """Dati incorporati nella pagina: `__NEXT_DATA__`, stato di Angular, flight data, `__NUXT_DATA__`."""
    if not html:
        return []
    found: list[Any] = []
    for ident, text in _scripts(html):
        if ident == "__NEXT_DATA__":
            data = _loads(text)
        elif ident == "ng-state" or ident.endswith("-state"):
            data = _ng_state(text)
        elif ident == "__NUXT_DATA__":
            try:
                data = unflatten(_loads(text))
            except ValueError:
                data = None
        else:
            continue
        if data is not None:
            found.append(data)
    found.extend(flight_values(html))
    return found


def unique_postings(data: list[Any]) -> list[dict[str, Any]]:
    """Oggetti che sembrano annunci (titolo e link o id, `json_jobs`) in più blocchi di dati, senza doppioni."""
    from searchjob.jobs.json_jobs import job_list

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for block in data:
        for item in job_list(block):
            try:
                key = json.dumps(item, sort_keys=True, default=str)
            except (ValueError, RecursionError):  # riferimento circolare (devalue li ammette) o troppo annidato
                key = str(id(item))
            if key not in seen:
                seen.add(key)
                out.append(item)
    return out


def postings(html: str) -> list[dict[str, Any]]:
    """Annunci nei dati incorporati della pagina (serve anche a contarli nella classificazione)."""
    return unique_postings(extract(html))
