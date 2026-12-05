"""Dati grezzi delle pagine lette col browser (spec js-formati §6): per ogni fonte l'ultima pagina resa (HTML), lo stato
JavaScript e le risposte JSON pubbliche (le stesse regole di `endpoint_probe.public_data`), in un JSON nostro sotto
`data/grezzi/<id della fonte>/`. Mai nel repo, solo l'ultimo giro, cancellati dopo 7 giorni o a richiesta.

Prima di scrivere si tolgono email, telefoni e referenti (`contacts.strip_contacts`, anche nei valori del JSON) e non si
salvano mai le intestazioni delle richieste (cookie, token). La cartella è l'id della fonte, mai il suo nome. Un errore
di disco non ferma la fonte: i dati grezzi sono un aiuto, non parte della lettura."""

import json
import logging
import os
import shutil
import time
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from searchjob.core.paths import DATA_DIR

if TYPE_CHECKING:
    from searchjob.jobs.render import Rendered

log = logging.getLogger(__name__)

RAW_DIR = DATA_DIR / "grezzi"
FILE_NAME = "giro.json"
FORMAT = "searchjob-dati-grezzi"
KEEP_SECONDS = 7 * 24 * 3600
FILE_MAX = 8 * 1024 * 1024  # byte del file di un giro
PAGES_MAX = 20  # pagine di un giro
HTML_MAX = 1_000_000  # caratteri della pagina salvati: togliere i contatti costa circa 1 s per MB
BODY_MAX = 500_000  # caratteri di una risposta o di uno stato JavaScript
PHONE_DIGITS = 8  # un numero JSON con almeno tante cifre può essere un telefono: passa dal filtro dei contatti


def folder(source_id: Any) -> Path:
    """Cartella della fonte: solo il suo id (UUID) in esadecimale, così nessun nome porta fuori da `RAW_DIR`."""
    return RAW_DIR / uuid.UUID(str(source_id)).hex


def _file(source_id: Any) -> Path | None:
    try:
        return folder(source_id) / FILE_NAME
    except ValueError:
        return None


def _expired(path: Path, now: float | None = None) -> bool:
    return (now or time.time()) - path.stat().st_mtime > KEEP_SECONDS


def purge() -> None:
    """Toglie i giri più vecchi di 7 giorni (e le cartelle rimaste senza file). Tocca solo le cartelle con un id."""
    if not RAW_DIR.is_dir():
        return
    now = time.time()
    for child in RAW_DIR.iterdir():
        try:
            if not child.is_dir() or uuid.UUID(child.name).hex != child.name:
                continue
        except ValueError:
            continue
        path = child / FILE_NAME
        try:
            stale = not path.exists() or _expired(path, now)
        except OSError:
            continue
        if stale:
            shutil.rmtree(child, ignore_errors=True)


def info(source_id: Any) -> dict[str, Any] | None:
    """Data e dimensione dei dati grezzi della fonte; None se non ci sono o sono scaduti (e allora si cancellano)."""
    path = _file(source_id)
    if path is None or not path.is_file():
        return None
    if _expired(path):
        shutil.rmtree(path.parent, ignore_errors=True)
        return None
    stat = path.stat()
    return {"saved_at": datetime.fromtimestamp(stat.st_mtime, UTC), "size": stat.st_size}


def read(source_id: Any) -> bytes | None:
    """Il JSON del giro, se c'è, non è scaduto ed è un nostro file leggibile (uno rovinato vale come assente)."""
    path = _file(source_id)
    if path is None or info(source_id) is None:
        return None
    data = path.read_bytes()
    try:
        parsed = json.loads(data)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(parsed, dict) and parsed.get("format") == FORMAT else None


def delete(source_id: Any) -> bool:
    path = _file(source_id)
    if path is None or not path.parent.is_dir():
        return False
    shutil.rmtree(path.parent, ignore_errors=True)
    return True


def _strip(text: str) -> str:
    from searchjob.jobs.contacts import (
        strip_contacts,  # import ritardato: contacts → manual → fonti → render
    )

    return strip_contacts(text) if text else text


def _clean(value: Any) -> Any:
    """Valori del JSON senza contatti; i numeri lunghi che sembrano telefoni diventano «[contatto]»."""
    if isinstance(value, str):
        return _strip(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and len(str(abs(value))) >= PHONE_DIGITS:
        return value if _strip(str(value)) == str(value) else "[contatto]"
    if isinstance(value, dict):
        return {_strip(str(k)): _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


def _body(text: str) -> tuple[Any, bool]:
    """Corpo JSON come dato (ripulito valore per valore); troppo lungo o non leggibile resta testo ripulito."""
    if len(text) > BODY_MAX:
        return _strip(text[:BODY_MAX]), True
    try:
        return _clean(json.loads(text)), False
    except (ValueError, RecursionError):  # JSON rotto o annidato oltre il limite (J2-6)
        return _strip(text), False


def _page(url: str, rendered: Rendered) -> dict[str, Any]:
    """Pagina già accorciata da `_trimmed` (solo risposte pubbliche), ripulita dei contatti."""
    html = rendered.html or ""
    responses = []
    for cap in rendered.json_responses:
        body, truncated = _body(cap.body)
        responses.append({"url": _strip(cap.url), "method": cap.method, "status": cap.status,
                          "content_type": cap.content_type, "body": body, "truncated": truncated})
    return {"url": _strip(url), "read_at": datetime.now(UTC).isoformat(), "status": rendered.status,
            "reason": rendered.reason, "html": _strip(html[:HTML_MAX]), "html_truncated": len(html) > HTML_MAX,
            "state": {_strip(name): _body(text)[0] for name, text in rendered.state.items()},
            "responses": responses}


def _trimmed(rendered: Rendered) -> Rendered:
    """Copia leggera della pagina resa da tenere in memoria fino a `flush`: HTML, stati e corpi già accorciati ai tetti
    (un carattere in più dice che erano più lunghi) e solo le risposte pubbliche."""
    from searchjob.jobs import endpoint_probe
    from searchjob.jobs.render import Rendered

    html = rendered.html or ""
    public = [replace(cap, body=cap.body[:BODY_MAX + 1], request_headers={})
              for cap in rendered.json_responses if endpoint_probe.is_public(cap, html)]
    return Rendered(html=html[:HTML_MAX + 1], json_responses=public, status=rendered.status, reason=rendered.reason,
                    state={name: text[:BODY_MAX + 1] for name, text in rendered.state.items()})


def _chars(rendered: Rendered) -> int:
    return (len(rendered.html) + sum(len(c.body) for c in rendered.json_responses)
            + sum(len(t) for t in rendered.state.values()))


def _write(source_id: Any, data: dict[str, Any]) -> None:
    """Scrittura atomica del giro: file temporaneo con nome unico, poi sostituzione."""
    purge()
    target = folder(source_id)
    target.mkdir(parents=True, exist_ok=True)
    temp = target / f"{FILE_NAME}.{uuid.uuid4().hex}.tmp"
    try:
        temp.write_bytes(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        os.replace(temp, target / FILE_NAME)
    finally:
        temp.unlink(missing_ok=True)


class RawRun:
    """Dati grezzi del giro di una fonte. `add` tiene in memoria la pagina resa (già accorciata, nessun disco), `flush`
    ripulisce e scrive una volta sola, fuori dalle sessioni del database: sostituisce il giro di prima."""

    def __init__(self, source_id: Any) -> None:
        self.source_id = source_id
        self.pending: list[tuple[str, str, Rendered]] = []  # indirizzo, ora di lettura, pagina accorciata
        self.skipped = 0
        self._chars = 0

    def add(self, url: str, rendered: Rendered) -> RawRun:
        if self.source_id is None:
            return self
        try:
            if len(self.pending) >= PAGES_MAX or self._chars > FILE_MAX:
                self.skipped += 1
                return self
            page = _trimmed(rendered)
            self.pending.append((url, datetime.now(UTC).isoformat(), page))
            self._chars += _chars(page)
        except Exception:  # noqa: BLE001 - i dati grezzi sono un aiuto: la fonte va avanti senza
            log.warning("Dati grezzi della fonte %s non tenuti", self.source_id, exc_info=True)
        return self

    def __enter__(self) -> RawRun:
        return self

    def __exit__(self, *_: object) -> None:
        self.flush()  # anche se la pagina non si è letta: il motivo resta nei dati grezzi

    def flush(self) -> None:
        """Ripulisce le pagine del giro e le scrive; senza pagine rese resta il giro di prima."""
        if self.source_id is None or not (self.pending or self.skipped):
            return
        try:
            pages, size, skipped = [], 0, self.skipped
            for url, read_at, rendered in self.pending:
                page = {**_page(url, rendered), "read_at": read_at}
                page_size = len(json.dumps(page, ensure_ascii=False).encode("utf-8"))
                if size + page_size > FILE_MAX:
                    skipped += 1
                    continue
                pages.append(page)
                size += page_size
            _write(self.source_id, {"format": FORMAT, "version": 1, "source_id": str(uuid.UUID(str(self.source_id))),
                                    "saved_at": datetime.now(UTC).isoformat(), "pages": pages,
                                    "skipped_pages": skipped})
        except Exception:  # noqa: BLE001 - disco pieno o cartella bloccata: la fonte va avanti senza dati grezzi
            log.warning("Dati grezzi della fonte %s non salvati", self.source_id, exc_info=True)


def _entry(page_id: str, when: str, method: str, url: str, status: int, mime: str, text: str) -> dict[str, Any]:
    return {"pageref": page_id, "startedDateTime": when, "time": 0,
            "request": {"method": method, "url": url, "httpVersion": "HTTP/1.1", "cookies": [], "headers": [],
                        "queryString": [], "headersSize": -1, "bodySize": -1},
            "response": {"status": status, "statusText": "", "httpVersion": "HTTP/1.1", "cookies": [], "headers": [],
                         "content": {"size": len(text.encode("utf-8")), "mimeType": mime, "text": text},
                         "redirectURL": "", "headersSize": -1, "bodySize": -1},
            "cache": {}, "timings": {"send": 0, "wait": 0, "receive": 0}}


def to_har(raw: bytes) -> bytes:
    """Lo stesso giro in formato HAR 1.2, da aprire negli strumenti per sviluppatori del browser: pagine e risposte
    già ripulite, senza intestazioni né cookie."""
    data = json.loads(raw)
    pages: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    for number, page in enumerate(data.get("pages") or [], start=1):
        page_id, when = f"pagina_{number}", page.get("read_at") or data.get("saved_at") or ""
        pages.append({"startedDateTime": when, "id": page_id, "title": page.get("url") or "", "pageTimings": {}})
        entries.append(_entry(page_id, when, "GET", page.get("url") or "", page.get("status") or 0, "text/html",
                              page.get("html") or ""))
        for r in page.get("responses") or []:
            body = r.get("body")
            text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
            entries.append(_entry(page_id, when, r.get("method") or "GET", r.get("url") or "", r.get("status") or 0,
                                  r.get("content_type") or "application/json", text))
    log_ = {"version": "1.2", "creator": {"name": "SearchJob", "version": "1"}, "pages": pages, "entries": entries}
    return json.dumps({"log": log_}, ensure_ascii=False).encode("utf-8")
