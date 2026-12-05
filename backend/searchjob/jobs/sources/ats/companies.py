"""Cerca un'azienda per nome in `catalog/aziende_ats.yaml` (scritto a mano con `scripts/stapply_aziende.py`).

Solo proposte: nessuna fonte si aggiunge da qui. File assente, vuoto o rotto → nessuna proposta."""

from dataclasses import dataclass

from searchjob.catalog import files
from searchjob.jobs.sources.ats import VENDORS
from searchjob.jobs.sources.ats.detect import detect_ats

FILE = "aziende_ats.yaml"
LIMIT = 8


@dataclass(frozen=True)
class AtsCompany:
    name: str
    vendor: str
    url: str


def _valid(entry: object) -> AtsCompany | None:
    """La voce solo se l'indirizzo è davvero di una piattaforma che sappiamo leggere."""
    if not isinstance(entry, dict):
        return None
    name, url = str(entry.get("nome") or ""), str(entry.get("url") or "")
    try:
        found = detect_ats(url) if url.startswith("https://") else None
    except ValueError:
        return None
    if not (name and found and found[0] == entry.get("ats") and found[0] in VENDORS):
        return None
    return AtsCompany(name, found[0], url)


def search(query: str) -> list[AtsCompany]:
    wanted = query.strip().casefold()
    entries = files.load_yaml(FILE).get("aziende")
    if len(wanted) < 2 or not isinstance(entries, list):
        return []
    matches = [e for e in entries if isinstance(e, dict) and wanted in str(e.get("nome") or "").casefold()]
    matches.sort(key=lambda e: (not str(e["nome"]).casefold().startswith(wanted), str(e["nome"]).casefold()))
    return [c for c in map(_valid, matches) if c][:LIMIT]
