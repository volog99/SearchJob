"""Lettura della classificazione ESCO in italiano dall'API pubblica della Commissione europea, a pagine.

API verificata dal vivo il 07/12/2026 (https://ec.europa.eu/esco/api, versione 1.1.3): `GET /search?type=occupation
|skill&language=it&limit=100&offset=<n>&full=true`. `offset` è il numero della pagina, non della voce; `total` dice
quante voci ci sono (2942 mestieri e 13485 competenze, l'ultima pagina conferma il conto); oltre la fine: zero voci.
Con `full=true` ogni voce porta le etichette alternative (`alternativeLabel.it`), il gruppo ISCO
(`_links.broaderIscoGroup[].code`; i mestieri figli non l'hanno e si usa la prima parte di `code`), il tipo di
competenza (`_links.hasSkillType`) e le competenze essenziali e facoltative del mestiere (`_links.hasEssentialSkill`,
`hasOptionalSkill`). L'API non dice né la data di modifica né la versione dei dati: si fissa `selectedVersion`
(v1.2.0 e v1.2.1 rispondono con 3039 mestieri e 13939 competenze, la predefinita con 2942; una versione che non c'è
dà 500 «Invalid ESCO version»).

Ritmo educato: pausa tra le richieste, al massimo `parallel` insieme con un freno comune (`Pace`: un 429 o un
`Retry-After` ferma tutte e riporta a una alla volta), riprova con attesa crescente sugli errori temporanei; tetto di
tempo per pagina e di dimensione per risposta. Le richieste sono uguali per tutti: nessun
dato dell'utente esce dal PC.

Licenza: ESCO è della Commissione europea, riuso gratuito con citazione della fonte (decisione 2011/833/UE, vedi
`scripts/esco_download.py`). I file ricostruiti hanno le stesse colonne usate da `jobs/esco.py`."""

import contextlib
import json
import math
import re
import threading
import time
from collections.abc import Callable, Iterator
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

NO_NETWORK = ("Non riesco a raggiungere il sito ESCO della Commissione europea: controlla la connessione. "
              "Riprendo da dove mi ero fermato.")
BUSY = "Il sito ESCO non risponde o è occupato. Riprendo da dove mi ero fermato."
BAD_FORMAT = "Il sito ESCO ha risposto in un formato che non conosco: i dati ESCO restano quelli di prima."

_transport: httpx.BaseTransport | None = None  # sostituito nei test
_sleep: Callable[[float], None] = time.sleep
_clock: Callable[[], float] = time.monotonic


class EscoDownloadError(Exception):
    """Errore dello scaricamento con il messaggio per l'utente, in italiano. `temporary`: rete o sito occupato, si
    riprende da soli più tardi (`retry_in` secondi, se il sito l'ha chiesto); `missing_version`: versione che non c'è."""

    def __init__(self, message: str, *, temporary: bool = False, retry_in: float | None = None,
                 missing_version: bool = False) -> None:
        super().__init__(message)
        self.temporary, self.retry_in, self.missing_version = temporary, retry_in, missing_version


class _Status(Exception):  # noqa: N818 - uso interno: risposta HTTP di errore già letta (poco)
    def __init__(self, code: int, retry: str | None, text: str) -> None:
        super().__init__(code)
        self.code, self.retry_after, self.text = code, retry, text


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
        if response.status_code >= 400:
            head = bytearray()
            for chunk in response.iter_bytes():
                head += chunk
                if len(head) > 65_536:
                    break
            raise _Status(response.status_code, response.headers.get("Retry-After"),
                          head.decode("utf-8", "replace"))
        if response.is_redirect:
            raise EscoDownloadError(BAD_FORMAT)
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise EscoDownloadError(BAD_FORMAT)
    return json.loads(body)


class Pace:
    """Freno comune alle richieste in parallelo: un 429 o un `Retry-After` ferma tutte le richieste per quel tempo
    e da lì si va una richiesta alla volta."""

    def __init__(self, parallel: int = 1) -> None:
        self.limit, self.active, self.until = max(1, parallel), 0, 0.0
        self._cond = threading.Condition()

    def hold(self, seconds: float) -> None:
        with self._cond:
            self.until, self.limit = max(self.until, _clock() + seconds), 1

    @contextlib.contextmanager
    def slot(self) -> Iterator[None]:
        with self._cond:
            while self.active >= self.limit:
                self._cond.wait(timeout=1.0)
            self.active += 1
            wait = self.until - _clock()
        try:
            if wait > 0:
                _sleep(wait)
            yield
        finally:
            with self._cond:
                self.active -= 1
                self._cond.notify_all()


def next_versions(version: str) -> list[str]:
    """Le versioni che possono seguire `version` (v1.2.1 → v1.2.2, v1.3.0, v2.0.0), nell'ordine da provare."""
    match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        return []
    major, minor, patch = (int(n) for n in match.groups())
    return [f"v{major}.{minor}.{patch + 1}", f"v{major}.{minor + 1}.0", f"v{major + 1}.0.0"]


def version_totals(http: httpx.Client, version: str, *, pace: Pace | None = None) -> tuple[int, int] | None:
    """Mestieri e competenze della versione (due richieste, una sola se non c'è); `None` se non c'è o se la prima
    pagina non ha il formato atteso. L'API risponde 500 «Invalid ESCO version» a una versione che non c'è
    (verificato il 07/12/2026)."""
    try:
        data = get_page(http, "occupation", 0, full=True, version=version, limit=1, pace=pace, retry_5xx=False)
        if not data["total"] or not occupations(data):
            return None
        _sleep(PAUSE)
        skill = get_page(http, "skill", 0, full=True, version=version, limit=1, pace=pace, retry_5xx=False)
    except EscoDownloadError as exc:
        if exc.missing_version:
            return None
        raise
    return (int(data["total"]), int(skill["total"])) if skill["total"] and skills(skill) else None


def get_page(http: httpx.Client, kind: str, page: int, *, full: bool = True, version: str | None = None,
             limit: int | None = None, pace: Pace | None = None, retry_5xx: bool = True) -> dict[str, Any]:
    """Una pagina della ricerca ESCO (`kind`: occupation o skill), con riprova e attesa crescente."""
    params: dict[str, Any] = {"type": kind, "language": "it", "limit": limit or PAGE, "offset": page,
                              "full": str(full).lower()}
    if version:
        params["selectedVersion"] = version
    pace = pace or Pace()
    deadline = _clock() + PAGE_DEADLINE
    for attempt in range(1, MAX_TRIES + 1):
        wait, braked = min(MAX_WAIT, 2.0**attempt), False
        try:
            with pace.slot():
                try:
                    data = _get_json(http, params)
                except _Status as exc:
                    # freno con il posto ancora occupato: liberato prima, una richiesta in attesa partiva lo stesso
                    asked = retry_after(exc.retry_after)
                    if exc.code == 429 or (exc.code in RETRY_STATUS and asked is not None):
                        if asked is None or asked <= MAX_WAIT:
                            pace.hold(max(wait, asked or 0.0))
                    raise
        except _Status as exc:
            if exc.code in (400, 404, 500) and "invalid esco version" in exc.text.lower():
                raise EscoDownloadError(BAD_FORMAT, missing_version=True) from exc
            if exc.code not in RETRY_STATUS or (exc.code >= 500 and not retry_5xx):
                raise EscoDownloadError(f"Il sito ESCO ha rifiutato la richiesta (codice {exc.code}): "
                                        "riprova più tardi.", temporary=exc.code >= 500) from exc
            asked = retry_after(exc.retry_after)
            if asked is not None and asked > MAX_WAIT:
                minutes = math.ceil(asked / 60)
                raise EscoDownloadError(f"Il sito ESCO chiede di aspettare {minutes} minuti. Riprendo da dove mi "
                                        "ero fermato.", temporary=True, retry_in=asked) from exc
            wait, message, tries = max(wait, asked or 0.0), BUSY, MAX_TRIES
            braked = exc.code == 429 or asked is not None
        except httpx.ConnectError as exc:  # anche il nome che non si risolve: rete assente
            if attempt >= OFFLINE_TRIES:
                raise EscoDownloadError(NO_NETWORK, temporary=True) from exc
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
            raise EscoDownloadError(message, temporary=True)
        if not braked:  # con il freno l'attesa la fa `slot()` prima della prossima richiesta
            _sleep(wait)
    raise EscoDownloadError(BUSY, temporary=True)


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
