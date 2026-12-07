"""Lettura della classificazione ESCO in italiano dall'API pubblica della Commissione europea, a pagine.

API verificata dal vivo il 07/12/2026 (https://ec.europa.eu/esco/api, versione 1.1.3): `GET /search?type=occupation
|skill&language=it&limit=100&offset=<n>&full=true`. `offset` è il numero della pagina, non della voce; `total` dice
quante voci ci sono (2942 mestieri e 13485 competenze, l'ultima pagina conferma il conto); oltre la fine: zero voci.
Con `full=true` ogni voce porta le etichette alternative (`alternativeLabel.it`), il gruppo ISCO
(`_links.broaderIscoGroup[].code`; i mestieri figli non l'hanno e si usa la prima parte di `code`), il tipo di
competenza (`_links.hasSkillType`) e le competenze essenziali e facoltative del mestiere (`_links.hasEssentialSkill`,
`hasOptionalSkill`). L'API non dice né la data di modifica né la versione dei dati.

Ritmo educato: una richiesta alla volta con una pausa, riprova con attesa crescente sugli errori temporanei e rispetto
di `Retry-After`; tetto di tempo per pagina e di dimensione per risposta. Le richieste sono uguali per tutti: nessun
dato dell'utente esce dal PC.

Licenza: ESCO è della Commissione europea, riuso gratuito con citazione della fonte (decisione 2011/833/UE, vedi
`scripts/esco_download.py`). I file ricostruiti hanno le stesse colonne usate da `jobs/esco.py`."""

import json
import math
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

API_URL = "https://ec.europa.eu/esco/api/search"
PAGE = 100
PAUSE = 1.0  # secondi tra due richieste
MAX_TRIES = 6  # errori temporanei (429, 5xx, rete lenta)
OFFLINE_TRIES = 3  # senza rete si avvisa presto
MAX_WAIT = 300.0  # un `Retry-After` più lungo non si aspetta in un lavoro: si riprova più tardi
PAGE_DEADLINE = 900.0  # tetto di tempo per una pagina, tentativi compresi
MAX_BYTES = 40_000_000  # una pagina di 100 mestieri pesa circa 3 MB
TIMEOUT = httpx.Timeout(120.0, connect=15.0)  # una pagina di mestieri può chiedere 30 s
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
HEADERS = {"Accept": "application/json", "User-Agent": "SearchJob (strumento personale)"}

NO_NETWORK = ("Non riesco a raggiungere il sito ESCO della Commissione europea: controlla la connessione e riprova. "
              "Riprendo da dove mi ero fermato.")
BUSY = "Il sito ESCO non risponde o è occupato: riprova più tardi. Riprendo da dove mi ero fermato."
BAD_FORMAT = "Il sito ESCO ha risposto in un formato che non conosco: i dati ESCO restano quelli di prima."

_transport: httpx.BaseTransport | None = None  # sostituito nei test
_sleep: Callable[[float], None] = time.sleep
_clock: Callable[[], float] = time.monotonic


class EscoDownloadError(Exception):
    """Errore dello scaricamento con il messaggio per l'utente, in italiano."""


def client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT, transport=_transport, headers=HEADERS, follow_redirects=False)


def retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    """Secondi chiesti da `Retry-After` (numero o data HTTP); `None` se manca o non si legge."""
    text = (value or "").strip()
    if not text:
        return None
    if text.isdigit():
        return float(text)
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - (now or datetime.now(UTC))).total_seconds())


def _get_json(http: httpx.Client, params: dict[str, Any]) -> Any:
    body = bytearray()
    with http.stream("GET", API_URL, params=params) as response:
        response.raise_for_status()
        if response.is_redirect:
            raise EscoDownloadError(BAD_FORMAT)
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise EscoDownloadError(BAD_FORMAT)
    return json.loads(body)


def get_page(http: httpx.Client, kind: str, page: int, *, full: bool = True, limit: int = PAGE) -> dict[str, Any]:
    """Una pagina della ricerca ESCO (`kind`: occupation o skill), con riprova e attesa crescente."""
    params = {"type": kind, "language": "it", "limit": limit, "offset": page, "full": str(full).lower()}
    deadline = _clock() + PAGE_DEADLINE
    for attempt in range(1, MAX_TRIES + 1):
        wait = min(MAX_WAIT, 2.0**attempt)
        try:
            data = _get_json(http, params)
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code not in RETRY_STATUS:
                raise EscoDownloadError(f"Il sito ESCO ha rifiutato la richiesta (codice {code}): riprova più tardi."
                                        ) from exc
            asked = retry_after(exc.response.headers.get("Retry-After"))
            if asked is not None and asked > MAX_WAIT:
                minutes = math.ceil(asked / 60)
                raise EscoDownloadError(f"Il sito ESCO chiede di aspettare {minutes} minuti: riprova più tardi. "
                                        "Riprendo da dove mi ero fermato.") from exc
            wait, message, tries = max(wait, asked or 0.0), BUSY, MAX_TRIES
        except httpx.ConnectError as exc:  # anche il nome che non si risolve: rete assente
            if attempt >= OFFLINE_TRIES:
                raise EscoDownloadError(NO_NETWORK) from exc
            message, tries = NO_NETWORK, OFFLINE_TRIES
        except httpx.TransportError:  # tempo scaduto, connessione chiusa a metà
            message, tries = BUSY, MAX_TRIES
        except (ValueError, UnicodeDecodeError) as exc:  # JSON rotto
            raise EscoDownloadError(BAD_FORMAT) from exc
        else:
            if not isinstance(data, dict) or not isinstance(data.get("total"), int):
                raise EscoDownloadError(BAD_FORMAT)
            return data
        if attempt >= tries or _clock() + wait > deadline:
            raise EscoDownloadError(message)
        _sleep(wait)
    raise EscoDownloadError(BUSY)


def _results(data: dict[str, Any]) -> list[dict[str, Any]]:
    embedded = data.get("_embedded") or {}
    results = embedded.get("results") if isinstance(embedded, dict) else None
    return [r for r in results or [] if isinstance(r, dict) and isinstance(r.get("uri"), str)]


def _label(item: dict[str, Any]) -> str:
    labels = item.get("preferredLabel")
    text = labels.get("it") if isinstance(labels, dict) else None
    return str(text or item.get("title") or "").strip()


def _alts(item: dict[str, Any]) -> list[str]:
    labels = item.get("alternativeLabel")
    found = labels.get("it") if isinstance(labels, dict) else None
    return [str(a).strip() for a in found or [] if str(a).strip()]


def _links(item: dict[str, Any], name: str) -> list[dict[str, Any]]:
    links = (item.get("_links") or {}).get(name) or []
    return [link for link in (links if isinstance(links, list) else [links]) if isinstance(link, dict)]


def _uris(item: dict[str, Any], name: str) -> list[str]:
    return [str(link["uri"]) for link in _links(item, name) if link.get("uri")]


def _last_segment(uri: str) -> str:
    return uri.rstrip("/").rsplit("/", 1)[-1]


def occupations(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Mestieri di una pagina: etichette, gruppo ISCO e competenze essenziali e facoltative."""
    out = []
    for item in _results(data):
        code = str(item.get("code") or "")
        isco = next((str(g["code"]) for g in _links(item, "broaderIscoGroup") if g.get("code")), "")
        out.append({"uri": item["uri"], "label": _label(item), "alt": _alts(item), "isco": isco or code.split(".")[0],
                    "code": code, "status": str(item.get("status") or ""),
                    "essential": _uris(item, "hasEssentialSkill"), "optional": _uris(item, "hasOptionalSkill")})
    return out


SKILL_TYPES = {"knowledge": "knowledge", "skill": "skill/competence"}  # come nei CSV di ESCO


def skills(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Competenze di una pagina: etichette, tipo e livello di riuso."""
    out = []
    for item in _results(data):
        kind = next(iter(_uris(item, "hasSkillType")), "")
        reuse = next(iter(_uris(item, "hasReuseLevel")), "")
        out.append({"uri": item["uri"], "label": _label(item), "alt": _alts(item),
                    "type": SKILL_TYPES.get(_last_segment(kind), _last_segment(kind) if kind else ""),
                    "reuse": _last_segment(reuse) if reuse else "", "status": str(item.get("status") or "")})
    return out


def first_labels(data: dict[str, Any]) -> list[list[str]]:
    """(URI, etichetta) delle voci di una pagina, per l'impronta che dice se l'API è cambiata."""
    return [[item["uri"], _label(item)] for item in _results(data)]
