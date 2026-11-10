"""Stima offline del netto mensile da RAL (spec Annunci affidabili §6.1), da tabelle YAML con fonte e data.
Addizionale comunale dal CSV ufficiale MEF (scaricato con scripts/fisco_download.py, non nel repository).
Ogni dato mancante toglie solo la sua parte e lo dice nelle note: mai numeri inventati."""

import csv
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from searchjob.jobs.geo import find_comune

DATA_DIR = Path(__file__).parent / "data"
ADDCOM_DIR = Path(__file__).resolve().parents[3] / "data" / "fisco"


@dataclass
class NetResult:
    value: float
    year_used: int
    notes: list[str] = field(default_factory=list)


@lru_cache
def _tables(year: int) -> dict[str, Any] | None:
    path = DATA_DIR / f"fisco_{year}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def _pick_year(year: int) -> tuple[dict[str, Any], int]:
    available = sorted(int(p.stem.split("_")[1]) for p in DATA_DIR.glob("fisco_*.yaml"))
    chosen = year if year in available else max([y for y in available if y <= year] or available)
    return _tables(chosen) or {}, chosen


def _progressive(amount: float, brackets: list[list[Any]], pct: bool = False) -> float:
    tax, lower = 0.0, 0.0
    for upper, rate in brackets:
        top = amount if upper is None else min(amount, upper)
        if top > lower:
            tax += (top - lower) * (rate / 100 if pct else rate)
        if upper is None or amount <= upper:
            break
        lower = upper
    return tax


def _regional(income: float, region: dict[str, Any]) -> float:
    if income <= region.get("esente_fino_a", 0):
        return 0.0
    if (flat := region.get("unica_se_fino_a")) and income <= flat[0]:
        return income * flat[1] / 100
    if "unica" in region:
        return income * region["unica"] / 100
    return _progressive(income, region["scaglioni"], pct=True)


def _num(text: str) -> float | None:
    text = (text or "").strip().rstrip("*")
    try:
        return float(text.replace(".", "").replace(",", ".")) if text else None
    except ValueError:
        return None


@lru_cache
def _addcom(year: int) -> dict[str, dict[str, str]]:
    path = ADDCOM_DIR / f"addcom_{year}.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", errors="replace") as f:
        return {row["CODICE_CATASTALE"]: row for row in csv.DictReader(f, delimiter=";")}


def _municipal(income: float, row: dict[str, str]) -> float | None:
    """Aliquota del comune per un lavoratore dipendente. «Esenzione fino a X» è una soglia, non una franchigia:
    sotto si paga zero, sopra si paga sull'intero reddito. «Applicabile a scaglione» = fasce progressive."""
    if (row.get("ALIQUOTA") or "").strip().endswith("*"):
        return None  # nessuna delibera per l'anno: si guarda l'anno prima
    exempt = _num(row.get("IMPORTO_ESENTE", "")) or 0
    bands: list[tuple[float, str]] = []
    for i in range(1, 13):
        rate = _num(row.get("ALIQUOTA" if i == 1 else f"ALIQUOTA_{i}", ""))
        text = " ".join((row.get("FASCIA" if i == 1 else f"FASCIA_{i}", "") or "").split())
        if rate is None:
            continue
        if text.lower().startswith("esenzione"):
            amount = re.search(r"([\d.]+,\d{2})", text)
            if amount and ("imponibili" in text or "dipendent" in text):
                exempt = max(exempt, _num(amount.group(1)) or 0)
            continue
        bands.append((rate, text))
    if exempt and income <= exempt:
        return 0.0
    if row.get("MULTIALIQ") != "SI" or not bands or any("unica" in t.lower() for _, t in bands) or len(bands) == 1:
        return income * (bands[0][0] if bands else 0) / 100
    brackets: list[list[Any]] = []
    for rate, text in bands:
        upper = re.search(r"fino ad? euro ([\d.]+(?:,\d+)?)", text, re.I)
        brackets.append([_num(upper.group(1)) if upper and "oltre" not in text.lower() else None, rate])
    if any(b[0] is None for b in brackets[:-1]):  # fasce non leggibili: stima prudente con l'aliquota più alta
        return income * max(r for _, r in brackets) / 100
    brackets[-1][0] = None
    return _progressive(income, brackets, pct=True)


def _region_of(province: str | None, tables: dict[str, Any]) -> str | None:
    return next((r for r, provs in tables["regione_provincia"].items() if province in provs), None)


def net_monthly(ral: float | None, *, comune: str | None = None, regione: str | None = None, months: int = 13,
                apprentice: bool = False, year: int | None = None) -> NetResult | None:
    if not ral or ral <= 0:
        return None
    t, used = _pick_year(year or 2026)
    notes = [f"stima con le tabelle {used}"] if year and used != year else []
    c = t["contributi_dipendente"]
    contributions = ral * (c["apprendista"] if apprentice else c["ordinario"])
    if ral > c["aggiuntiva_oltre"]:
        contributions += (min(ral, c["massimale"]) - c["aggiuntiva_oltre"]) * c["aggiuntiva"]
    income = ral - contributions
    gross_tax = _progressive(income, t["irpef_scaglioni"])
    d = t["detrazione_lavoro"]
    if income <= 15000:
        deduction = d["base_15k"]
    elif income <= 28000:
        deduction = d["base_28k"] + d["delta_28k"] * (28000 - income) / 13000
    elif income <= 50000:
        deduction = d["base_28k"] * (50000 - income) / 22000
    else:
        deduction = 0.0
    if 25000 < income <= 35000:
        deduction += d["maggiorazione_25_35k"]
    exempt_bonus, cw = 0.0, t["cuneo_detrazione"]
    if income <= 20000:
        exempt_bonus = income * next(p for upper, p in t["cuneo_esente"] if income <= upper)
    elif income <= cw["piena_fino"]:
        deduction += cw["importo"]
    elif income <= cw["azzerata_a"]:
        deduction += cw["importo"] * (cw["azzerata_a"] - income) / (cw["azzerata_a"] - cw["piena_fino"])
    net_tax = max(0.0, gross_tax - deduction)
    integrative = 0.0
    if income <= 15000 and gross_tax > deduction - 75:
        integrative = t["trattamento_integrativo"]
    elif 15000 < income <= 28000 and deduction > gross_tax:
        integrative = min(t["trattamento_integrativo"], deduction - gross_tax)
    found = find_comune(comune) if comune else None
    region_key = regione or (_region_of(found.get("p"), t) if found else None)
    region = t["addizionale_regionale"].get(region_key or "")
    regional = _regional(income, region) if region else 0.0
    if region is None:
        notes.append("addizionale regionale non inclusa (regione sconosciuta)")
    elif region.get("nota"):
        notes.append(region["nota"])
    municipal = None
    if found:
        for y in (used, used - 1):
            row = _addcom(y).get(found.get("cc", ""))
            if row and (municipal := _municipal(income, row)) is not None:
                if y != used:
                    notes.append(f"addizionale comunale {y} (delibera {used} non ancora pubblicata)")
                break
    if municipal is None:
        notes.append("addizionale comunale non inclusa")
    yearly = ral - contributions - net_tax - regional - (municipal or 0) + exempt_bonus + integrative
    return NetResult(round(yearly / months, 2), used, notes)


def forfettario(revenue: float | None, group: str, *, startup: bool = False,
                gestione: str = "gestione_separata", year: int | None = None) -> NetResult | None:
    if not revenue or revenue <= 0:
        return None
    t, used = _pick_year(year or 2026)
    f = t["forfettario"]
    coefficient = f["coefficienti"].get(group)
    if coefficient is None or gestione not in f["inps"]:
        return None
    income = revenue * coefficient
    contributions = income * f["inps"][gestione]
    tax = max(0.0, income - contributions) * (f["aliquota_startup"] if startup else f["aliquota"])
    return NetResult(round((revenue - contributions - tax) / 12, 2), used,
                     ["stima indicativa (regime forfettario, contributi dedotti nell'anno)"])


def posting_net(posting: Any) -> NetResult | None:
    """Netto mensile stimato di un annuncio con RAL (mensilità dal CCNL, se riconosciuto), come nel punteggio."""
    from searchjob.jobs.ccnl import match_ccnl

    ral = posting.salary_max or posting.salary_min
    if not ral or not (posting.salary_unit == "ral" or ral >= 10_000):
        return None
    contract = match_ccnl(f"{posting.title or ''} {posting.description or ''}")
    net = net_monthly(ral, comune=posting.comune or posting.location, months=contract.months if contract else 13)
    if net and contract:
        net.notes.append(f"{contract.months} mensilità ({contract.name})")
    return net
