"""Esportazione degli annunci in Excel o CSV (spec Fonti intelligenti §6).

Protezione dall'iniezione di formule (OWASP CSV Injection): le celle di testo che iniziano con
= + - @ tab o a capo ricevono un apice davanti; in Excel i testi non diventano mai formule."""

import csv
import io
import uuid
from typing import Any, Literal

import xlsxwriter

from searchjob.jobs.contacts import linkedin_search_link
from searchjob.jobs.models import Job, JobContact, JobMatch, JobPosting

HEADERS = ["Titolo", "Azienda", "Sede", "Contratto", "Orario", "RAL minima", "RAL massima", "Pubblicato",
           "Link annuncio", "Email candidatura", "Link candidatura", "Punteggio", "Contatti", "Ricerca LinkedIn",
           "Fonte", "Letto con", "Allegati"]
READ_WITH = {"pagina": "pagina", "browser": "browser", "json": "dati JSON", "documento": "documento"}  # spec js §6
_DANGER = ("=", "+", "-", "@", "\t", "\r")
Row = tuple[Job, JobMatch | None, list[JobContact]]


def _safe(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(_DANGER):
        return "'" + value
    return value


def _number(value: float | None) -> int | float | str:
    if value is None:
        return ""
    return int(value) if float(value).is_integer() else value


def _contacts(contacts: list[JobContact]) -> str:
    return "\n".join(f"{c.value} ({c.kind}, {c.origin}{', ' + c.source_url if c.source_url else ''})"
                     for c in contacts)


def _values(job: Job, match: JobMatch | None, contacts: list[JobContact], files: list[str]) -> list[Any]:
    p = JobPosting(**job.data)
    return [p.title or "", p.company or "", p.location or "", p.contract or "", p.schedule or "",
            _number(p.salary_min), _number(p.salary_max), p.posted_at or "", job.url or p.url or "",
            p.apply_email or "", p.apply_url or "", match.score if match else "", _contacts(contacts),
            linkedin_search_link(p.company, p.location), job.source, READ_WITH.get(p.read_with or "", ""),
            "\n".join(files)]


def export_jobs(rows: list[Row], fmt: Literal["xlsx", "csv"],
                attachments: dict[uuid.UUID, list[str]] | None = None) -> bytes:
    """`attachments`: nomi dei file salvati nei documenti per ogni annuncio (colonna «Allegati»)."""
    files = attachments or {}
    if fmt == "csv":  # i nomi dei file stanno uno per riga in una cella: l'apice va su ciascuno
        files = {job_id: [_safe(f) for f in names] for job_id, names in files.items()}
    return table_file("Annunci", HEADERS, [_values(*row, files.get(row[0].id, [])) for row in rows], fmt)


def table_file(name: str, headers: list[str], rows: list[list[Any]], fmt: Literal["xlsx", "csv"]) -> bytes:
    """Una tabella in Excel (foglio `name`) o CSV (`;`, BOM), senza formule eseguibili."""
    if fmt == "csv":  # l'apice serve solo al CSV; nell'xlsx le formule sono già spente
        out = io.StringIO()
        writer = csv.writer(out, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
        writer.writerow(headers)
        writer.writerows([[_safe(v) for v in row] for row in rows])
        return out.getvalue().encode("utf-8-sig")
    buffer = io.BytesIO()
    book = xlsxwriter.Workbook(buffer, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False,
                                        "strings_to_numbers": False})
    sheet = book.add_worksheet(name)
    bold = book.add_format({"bold": True})
    sheet.write_row(0, 0, headers, bold)
    for i, values in enumerate(rows, start=1):
        sheet.write_row(i, 0, values)
    sheet.freeze_panes(1, 0)
    book.close()
    return buffer.getvalue()
