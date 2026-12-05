#!/usr/bin/env python3
"""Aggiorna `catalog/aziende_ats.yaml`: aziende con annunci in Italia sugli ATS che SearchJob sa leggere.

Dati: dataset Stapply (github.com/kalil0321/ats-scrapers), CC0 1.0. Si lancia a mano, mai dall'app.
Il catalogo generato si committa (come `catalog/models.yaml`): non va in `.gitignore`.
I CSV (anche GB) si scorrono in streaming senza salvarli; il catalogo si riscrive solo se tutto è andato bene.
Uso, dalla cartella backend:
  uv run python ../scripts/stapply_aziende.py                 # tutti gli ATS (chiede conferma)
  uv run python ../scripts/stapply_aziende.py --ats join      # uno solo (ripetibile); gli altri restano
  uv run python ../scripts/stapply_aziende.py --si            # non chiede conferma
"""

import argparse
import csv
import io
import os
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import yaml

from searchjob.core.errors import friendly
from searchjob.jobs.sources.ats import VENDORS
from searchjob.jobs.sources.ats.detect import detect_ats

BASE = "https://storage.stapply.ai/jobs/v1/"
MANIFEST = BASE + "manifest.json"
LICENSE_URL = "https://github.com/kalil0321/ats-scrapers#license"
OUT = Path(__file__).resolve().parents[1] / "catalog" / "aziende_ats.yaml"
_ALIASES = {"join_com": "join"}  # nome nel dataset → nostro adattatore, dove differiscono
# bacheche con l'elenco aziende del dataset incompleto: l'indirizzo si ricava dall'annuncio
_BOARD = {"manatal": "https://www.careers-page.com/{}"}


def _say(text: str) -> None:
    sys.stdout.write(text + "\n")  # uscita dello script lanciato a mano
    sys.stdout.flush()


class _Body(io.RawIOBase):
    """Il corpo di una risposta come file: così `csv` vede anche gli a capo dentro i campi."""

    def __init__(self, chunks: Iterator[bytes]) -> None:
        self._chunks, self._left = chunks, b""

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:  # type: ignore[no-untyped-def]
        while not self._left:
            chunk = next(self._chunks, None)
            if chunk is None:
                return 0
            self._left = chunk
        size = min(len(buffer), len(self._left))
        buffer[:size], self._left = self._left[:size], self._left[size:]
        return size


@contextmanager
def _rows(client: httpx.Client, url: str, columns: set[str]) -> Iterator[Iterator[dict[str, str]]]:
    with client.stream("GET", url) as response:
        response.raise_for_status()
        text = io.TextIOWrapper(io.BufferedReader(_Body(response.iter_bytes())), encoding="utf-8-sig",
                                errors="replace", newline="")
        reader = csv.DictReader(text)
        if not columns <= set(reader.fieldnames or []):
            raise ValueError("il file scaricato non ha le colonne attese")
        yield reader


def _tenant(vendor: str, url: str) -> str | None:
    """Azienda riconosciuta dall'indirizzo, solo se è della piattaforma attesa."""
    try:
        found = detect_ats(url)
    except ValueError:
        return None
    return found[1].casefold() if found and found[0] == vendor else None


def _read_ats(client: httpx.Client, vendor: str, companies_csv: str, jobs_csv: str) -> list[dict]:
    by_tenant: dict[str, dict] = {}
    with _rows(client, companies_csv, {"name", "slug", "url"}) as rows:
        for row in rows:
            name, url = (row["name"] or "").strip(), (row["url"] or "").strip()
            tenant = _tenant(vendor, url)
            if not (name and tenant and url.startswith("https://")):
                continue
            entry = {"nome": name, "ats": vendor, "slug": (row["slug"] or "").strip(), "url": url}
            by_tenant[tenant] = entry
    # dopo la lettura: di un'azienda ripetuta vale solo l'ultima riga, anche per l'abbinamento dal nome
    by_name: dict[str, list[dict]] = {}
    for entry in by_tenant.values():
        by_name.setdefault(entry["nome"].casefold(), []).append(entry)
    counts: Counter[str] = Counter()
    unmatched = 0
    with _rows(client, jobs_csv, {"url", "company", "country_iso"}) as rows:
        for row in rows:
            if (row["country_iso"] or "").upper() != "IT":
                continue
            # dall'indirizzo dell'annuncio; se non lo dice (dominio proprio), dal nome, solo se non ambiguo
            url, company = row["url"] or "", (row["company"] or "").strip()
            tenant = _tenant(vendor, url)
            entry = by_tenant.get(tenant or "")
            # bacheca nota dall'indirizzo ma assente in elenco: precede l'abbinamento per nome
            if entry is None and vendor in _BOARD and tenant and company and url.startswith("https://"):
                entry = {"nome": company, "ats": vendor, "slug": tenant, "url": _BOARD[vendor].format(tenant)}
                by_tenant[tenant] = entry
            if entry is None:
                same = by_name.get(company.casefold(), [])
                entry = same[0] if len(same) == 1 else None
            if entry is None:
                unmatched += 1
            else:
                counts[entry["url"]] += 1
    entries = {e["url"]: e for e in by_tenant.values()}
    found = [{**entries[url], "annunci": n} for url, n in counts.items()]
    _say(f"{vendor}: {len(found)} aziende, {sum(counts.values())} annunci in Italia"
          f" ({unmatched} senza azienda riconosciuta)")
    return found


def _old_entries(out: Path, *, partial: bool) -> list[dict]:
    """Voci buone del catalogo di prima. File illeggibile: un giro parziale si ferma (perderebbe gli altri ATS),
    quello completo lo riscrive."""
    if not out.exists():
        return []
    try:
        data = yaml.safe_load(out.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        if partial:
            raise ValueError(f"il catalogo esistente è illeggibile ({out}): correggilo, cancellalo o rilancia "
                             "senza --ats") from None
        return []
    entries = data.get("aziende") if isinstance(data, dict) else None
    return [e for e in entries if isinstance(e, dict) and all(isinstance(e.get(k), str) for k in
            ("nome", "ats", "url"))] if isinstance(entries, list) else []


def _size(files: list[dict]) -> int:
    try:
        return sum(int(f.get("size_bytes") or 0) for f in files)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("il manifest indica la dimensione di un file in un formato non valido") from None


def _write(out: Path, entries: list[dict], generated: str) -> None:
    header = (f"# Aziende con annunci in Italia per piattaforma di selezione. Scritto da scripts/stapply_aziende.py.\n"
              f"# Fonte: dataset Stapply, {MANIFEST}\n"
              f"# Data: {datetime.now(ZoneInfo("Europe/Rome")).date().isoformat()} (snapshot del {generated})\n"
              f"# Licenza dei dati: CC0 1.0 ({LICENSE_URL})\n")
    entries.sort(key=lambda e: (str(e.get("nome")).casefold(), str(e.get("ats"))))
    body = yaml.safe_dump({"aziende": entries}, allow_unicode=True, sort_keys=False, width=200)
    temp = out.with_suffix(".tmp")
    try:
        temp.write_text(header + body, encoding="utf-8", newline="\n")
        os.replace(temp, out)  # il catalogo vecchio resta intero fino all'ultimo
    finally:
        temp.unlink(missing_ok=True)


def _run(chosen: list[str], client: httpx.Client, out: Path, ask: Callable[[str], str], yes: bool) -> int:
    response = client.get(MANIFEST)
    response.raise_for_status()
    manifest = response.json()
    jobs, companies = manifest["by_ats"], manifest["by_ats_companies"]
    available = {_ALIASES.get(name, name): name for name in jobs if name in companies}
    available = {vendor: name for vendor, name in available.items() if vendor in VENDORS}
    wanted = [_ALIASES.get(a, a) for a in chosen] or sorted(available)
    if unknown := [v for v in wanted if v not in available]:
        _say(f"ATS non disponibile: {', '.join(unknown)}. Si può scegliere tra: "
              f"{', '.join(sorted(available))}")
        return 1
    files = {v: (companies[available[v]], jobs[available[v]]) for v in wanted}
    if not all(str(f["csv"]).startswith(BASE) for pair in files.values() for f in pair):
        raise ValueError("il manifest indica indirizzi fuori dal sito del dataset")
    total = _size([f for pair in files.values() for f in pair])
    # il catalogo di prima si legge ora: se non va, si sa prima di scaricare GB
    kept = [e for e in _old_entries(out, partial=bool(chosen)) if e["ats"] not in wanted]
    size = f"{total / 1e9:.1f}".replace(".", ",")
    _say(f"ATS: {', '.join(wanted)}. Da scaricare: {size} GB")
    try:
        answer = "s" if yes else ask("Continuo? [s/N] ")
    except EOFError:
        answer = ""
    if answer.strip().lower() not in ("s", "si", "sì"):
        _say("Annullato: non ho scaricato nulla.")
        return 1
    entries = [e for vendor, (c, j) in files.items() for e in _read_ats(client, vendor, c["csv"], j["csv"])]
    entries += kept
    _write(out, entries, str(manifest.get("generated_at", ""))[:10])
    _say(f"Catalogo scritto: {out} ({len(entries)} voci)")
    return 0


def main(argv: list[str], *, client: httpx.Client | None = None, out: Path = OUT,
         ask: Callable[[str], str] = input) -> int:
    parser = argparse.ArgumentParser(description="Aggiorna il catalogo delle aziende italiane per ATS.")
    parser.add_argument("--ats", action="append", default=[], help="un solo ATS (ripetibile)")
    parser.add_argument("--si", action="store_true", help="scarica senza chiedere conferma")
    args = parser.parse_args(argv)
    csv.field_size_limit(2**31 - 1)  # le descrizioni degli annunci superano il limite di serie
    own = client or httpx.Client(timeout=httpx.Timeout(60), headers={"User-Agent": "SearchJob"})
    try:
        return _run(args.ats, own, out, ask, args.si)
    except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error,
            yaml.YAMLError) as exc:
        _say(f"Non riuscito, il catalogo non è cambiato: {friendly(exc, ours=True)}")
        return 1
    finally:
        if client is None:
            own.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
