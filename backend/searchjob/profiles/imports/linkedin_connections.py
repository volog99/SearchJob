"""`Connections.csv` dell'archivio LinkedIn (spec funzioni §2.1): le connessioni dell'utente, dati di terzi.

Si legge solo il file scelto dall'utente, dentro lo ZIP di «Scarica i tuoi dati» o da solo. Il file ha righe di
note prima dell'intestazione: si cerca la riga che comincia con `First Name`. Colonne dalla guida di LinkedIn
(a566336, letta il 07/12/2026); tutte facoltative: un export senza `Company` o `Position` tiene nome e URL.
"""

import csv
import io
import zipfile
from datetime import UTC, date, datetime
from pathlib import PurePosixPath
from typing import Any

from pydantic import BaseModel

from searchjob.profiles.imports.common import UnsupportedImport
from searchjob.profiles.imports.linkedin import BROKEN, ZIP_ERRORS

FILE = "connections.csv"
MAX_BYTES = 20 * 1024 * 1024  # 30.000 connessioni (il massimo di LinkedIn) stanno in pochi MB
MAX_ROWS = 30_000
COLUMNS = {"first name": "first_name", "last name": "last_name", "url": "url", "email address": "email",
           "company": "company", "position": "position", "connected on": "connected_on"}
OPTIONAL = ("Company", "Position", "Email Address")  # quelle che l'export potrebbe perdere (si dice nell'anteprima)
NOT_CONNECTIONS = ("Non è il file delle connessioni di LinkedIn: serve Connections.csv (LinkedIn → Impostazioni → "
                   "Privacy dei dati → Scarica i tuoi dati → Connessioni)")
TOO_BIG = "Connections.csv è troppo grande per un elenco di connessioni di LinkedIn"


class LinkedInConnection(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    url: str | None = None
    email: str | None = None
    company: str | None = None
    position: str | None = None
    connected_on: date | None = None


def _text(data: bytes) -> str:
    """Il CSV in chiaro, da solo o dentro lo ZIP; si legge al massimo `MAX_BYTES` (anche decompressi)."""
    if not data.startswith(b"PK"):
        if len(data) > MAX_BYTES:
            raise UnsupportedImport(TOO_BIG)
        return data.decode("utf-8-sig", errors="replace")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = next((i for i in archive.infolist() if not i.is_dir()
                         and PurePosixPath(i.filename).name.lower() == FILE), None)
            if info is None:
                raise UnsupportedImport(NOT_CONNECTIONS)
            with archive.open(info) as member:  # la dimensione dichiarata può mentire: si conta ciò che esce
                raw = member.read(MAX_BYTES + 1)
    except ZIP_ERRORS:
        raise UnsupportedImport(BROKEN) from None
    if len(raw) > MAX_BYTES:
        raise UnsupportedImport(TOO_BIG)
    return raw.decode("utf-8-sig", errors="replace")


def _header_at(lines: list[str]) -> int:
    """La riga con `First Name` e una colonna delle connessioni (`URL` o `Connected On`): anche `Profile.csv` comincia
    con `First Name`, ma descrive l'utente, non la sua rete."""
    for i, line in enumerate(lines[:50]):
        if line.lstrip('"').lower().startswith("first name"):
            fields = {f.strip().lower() for f in next(csv.reader([line]), [])}
            if fields & {"url", "connected on"}:
                return i
    raise UnsupportedImport(NOT_CONNECTIONS)


def _date(value: str) -> date | None:
    for fmt in ("%d %b %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=UTC).date()
        except ValueError:
            continue
    return None


def _row(raw: dict[str | None, Any]) -> LinkedInConnection:
    # una riga con più colonne dell'intestazione mette il resto sotto la chiave None (errore 394): si scarta
    clean = {COLUMNS[k.strip().lower()]: v.strip() or None for k, v in raw.items()
             if isinstance(k, str) and isinstance(v, str) and k.strip().lower() in COLUMNS}
    when = clean.pop("connected_on", None)
    return LinkedInConnection(**{k: v[:500] for k, v in clean.items() if v}, connected_on=_date(when or ""))


def _lines(data: bytes) -> list[str]:
    text = _text(data).replace("\r\n", "\n")
    if not text.strip():
        raise UnsupportedImport("Connections.csv è vuoto")
    lines = text.splitlines(keepends=True)
    return lines[_header_at(lines):]


def missing_columns(data: bytes) -> list[str]:
    """Le colonne facoltative che il file non ha (da dire nell'anteprima)."""
    header = next(csv.reader(io.StringIO(_lines(data)[0])), [])
    have = {h.strip().lower() for h in header}
    return [c for c in OPTIONAL if c.lower() not in have]


def missing_fields(data: bytes, rows: list[LinkedInConnection]) -> list[str]:
    """Colonne facoltative assenti, o presenti ma vuote in ogni riga (un export che le svuota senza toglierle)."""
    absent = set(missing_columns(data))
    return [c for c in OPTIONAL if c in absent or (rows and not any(getattr(r, COLUMNS[c.lower()]) for r in rows))]


def read_connections(data: bytes) -> list[LinkedInConnection]:
    """Connessioni del file, al massimo `MAX_ROWS`; solleva `UnsupportedImport` con un testo per l'utente."""
    try:
        reader = csv.DictReader(io.StringIO("".join(_lines(data))))
        return [_row(raw) for _, raw in zip(range(MAX_ROWS), reader, strict=False)]
    except csv.Error:  # es. un campo oltre il limite del modulo csv
        raise UnsupportedImport("Connections.csv non è un CSV leggibile: riscaricalo da LinkedIn") from None
